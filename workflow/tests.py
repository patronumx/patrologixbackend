import io

import pandas as pd
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Job, User


def make_user(username, role, **extra):
    user = User.objects.create_user(username=username, password='Test@12345', role=role, **extra)
    return user


class WorkflowTestCase(TestCase):
    def setUp(self):
        self.admin = make_user('admin_t', 'admin', is_staff=True, is_superuser=True)
        self.ops = make_user('ops_t', 'operations_manager')
        self.billing = make_user('billing_t', 'billing')
        self.payment = make_user('payment_t', 'payment')
        self.ar = make_user('ar_t', 'ar_denial')

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def make_job(self, claim_id='CLM-1', **fields):
        defaults = dict(patient_name='Jane Doe', patient_id='P1', insurance_provider='Aetna',
                        claim_amount=100, created_by=self.ops)
        defaults.update(fields)
        return Job.objects.create(claim_id=claim_id, **defaults)

    def post(self, user, job, action, **data):
        return self.client_for(user).post(f'/api/jobs/{job.id}/{action}/', data, format='json')


class HealthTests(WorkflowTestCase):
    def test_health_endpoint_is_public(self):
        response = APIClient().get('/api/health/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})


class TransitionTests(WorkflowTestCase):
    def test_full_payment_path(self):
        job = self.make_job()
        self.assertEqual(self.post(self.billing, job, 'submit').status_code, 200)
        job.refresh_from_db()
        self.assertEqual((job.status, job.current_role), ('accepted', 'payment'))

        response = self.post(self.payment, job, 'post_payment_full', payment_amount='100')
        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, 'paid_full')

    def test_denial_goes_to_ar_and_can_be_resubmitted(self):
        job = self.make_job()
        self.post(self.billing, job, 'submit')
        response = self.post(self.payment, job, 'post_payment_denied', reason='CO-50')
        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual((job.status, job.current_role), ('denied', 'ar_denial'))

        self.assertEqual(self.post(self.ar, job, 'resubmit_claim').status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, 'submitted')

    def test_payment_requires_amount(self):
        job = self.make_job(status='accepted', current_role='payment')
        response = self.post(self.payment, job, 'post_payment_full')
        self.assertEqual(response.status_code, 400)

    def test_history_is_recorded(self):
        job = self.make_job()
        self.post(self.billing, job, 'submit')
        self.assertTrue(job.history.filter(to_status='accepted').exists())


class PermissionTests(WorkflowTestCase):
    def test_staff_only_see_their_queue(self):
        self.make_job('CLM-B', current_role='billing')
        self.make_job('CLM-P', status='accepted', current_role='payment')
        ids = [j['claim_id'] for j in self.client_for(self.billing).get('/api/jobs/').json()['results']]
        self.assertEqual(ids, ['CLM-B'])

    def test_staff_cannot_act_on_other_queues(self):
        job = self.make_job(status='accepted', current_role='payment')
        self.assertEqual(self.post(self.billing, job, 'post_payment_full', payment_amount='1').status_code, 404)

    def test_only_admin_or_ops_can_close(self):
        job = self.make_job()
        self.assertEqual(self.post(self.billing, job, 'close_job').status_code, 403)
        self.assertEqual(self.post(self.ops, job, 'close_job').status_code, 200)

    def test_closed_job_is_locked(self):
        job = self.make_job()
        self.post(self.ops, job, 'close_job')
        self.assertEqual(self.post(self.ops, job, 'escalate', reason='x').status_code, 400)

    def test_non_admin_cannot_create_users(self):
        response = self.client_for(self.billing).post(
            '/api/users/', {'username': 'x', 'password': 'Xx!12345678', 'role': 'admin'}, format='json')
        self.assertEqual(response.status_code, 403)


class BulkUploadTests(WorkflowTestCase):
    def upload(self, rows, user=None):
        buffer = io.BytesIO()
        pd.DataFrame(rows).to_excel(buffer, index=False)
        buffer.seek(0)
        buffer.name = 'jobs.xlsx'
        return self.client_for(user or self.ops).post('/api/jobs/bulk_upload/', {'file': buffer}, format='multipart')

    def test_upload_creates_jobs_with_dates_and_notes(self):
        response = self.upload([{'Claim ID': 'CLM-10', 'Patient Name': 'Ava', 'Payer': 'Humana', 'Amount': 50,
                                 'Priority': 'Low', 'Service Date': '2024-02-03', 'Notes': 'attach EOB',
                                 'Claim / VID': 'VID-1'}])
        self.assertEqual(response.status_code, 201)
        job = Job.objects.get(claim_id='CLM-10')
        self.assertEqual(str(job.date_of_service), '2024-02-03')
        self.assertEqual(job.description, 'attach EOB')
        self.assertEqual(job.priority, 'normal')  # 'Low' is not a valid priority
        self.assertEqual(job.metadata, {'Claim / VID': 'VID-1'})

    def test_duplicate_row_does_not_block_others(self):
        self.make_job('CLM-DUP')
        response = self.upload([
            {'Claim ID': 'CLM-DUP', 'Patient Name': 'A'},
            {'Claim ID': 'CLM-NEW1', 'Patient Name': 'B'},
            {'Claim ID': 'CLM-NEW2', 'Patient Name': 'C'},
        ])
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Job.objects.filter(claim_id__in=['CLM-NEW1', 'CLM-NEW2']).count() == 2)
        self.assertEqual(len(response.json()['warnings']), 1)

    def test_missing_required_columns(self):
        response = self.upload([{'Payer': 'Aetna'}])
        self.assertEqual(response.status_code, 400)

    def test_billing_cannot_upload(self):
        response = self.upload([{'Claim ID': 'CLM-X', 'Patient Name': 'A'}], user=self.billing)
        self.assertEqual(response.status_code, 403)


class SummaryTests(WorkflowTestCase):
    def test_summary_counts(self):
        self.make_job('A')
        self.make_job('B', status='paid_full')
        self.make_job('C', status='escalated')
        data = self.client_for(self.ops).get('/api/jobs/summary/').json()
        self.assertEqual(data['total'], 3)
        self.assertEqual(data['completed'], 1)
        self.assertEqual(data['active'], 2)
        self.assertEqual(data['escalated'], 1)
        self.assertEqual(data['staff_count'], 4)
