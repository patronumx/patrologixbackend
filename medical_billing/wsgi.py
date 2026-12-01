"""
WSGI config for medical_billing project.

It exposes the WSGI callable as a module-level variable named ``application``
(``app`` is the same callable, for Vercel's Python runtime).
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'medical_billing.settings')

application = get_wsgi_application()

# Vercel has no release step, so migrations and account seeding run on cold start.
if os.environ.get('VERCEL') and os.environ.get('AUTO_MIGRATE', '1') == '1':
    from medical_billing import bootstrap
    bootstrap.run()

app = application
