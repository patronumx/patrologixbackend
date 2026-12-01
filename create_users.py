import os
import secrets
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'medical_billing.settings')
django.setup()

from workflow.models import User

users = [
    {
        "username": "admin",
        "password": "Admin@1234",
        "full_name": "System Administrator",
        "role": "admin",
        "user_type": "admin",
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "username": "ops_manager",
        "password": "OpsManager@1234",
        "full_name": "Operations Manager",
        "role": "operations_manager",
        "user_type": "employee",
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "username": "billing_staff",
        "password": "Billing@1234",
        "full_name": "Billing Staff",
        "role": "billing",
        "user_type": "employee",
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "username": "payment_staff",
        "password": "Payment@1234",
        "full_name": "Payment Posting Staff",
        "role": "payment",
        "user_type": "employee",
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "username": "ar_staff",
        "password": "ARDenial@1234",
        "full_name": "AR / Denial Staff",
        "role": "ar_denial",
        "user_type": "employee",
        "is_staff": False,
        "is_superuser": False,
    },
]

print("\n" + "="*55)
print("  NEXALITH — USER SEED SCRIPT")
print("="*55)

IS_PRODUCTION = os.environ.get("DJANGO_ENV") == "production"
generated = []

for u in users:
    obj, created = User.objects.get_or_create(username=u["username"])
    if not created:
        # Never touch existing accounts: passwords may have been changed by their owners.
        print(f"  [EXISTS]  {u['username']} | role={obj.role}")
        continue

    env_key = f"SEED_PASSWORD_{u['username'].upper()}"
    password = os.environ.get(env_key)
    if not password:
        if IS_PRODUCTION:
            password = secrets.token_urlsafe(12)
            generated.append((u["username"], password))
        else:
            password = u["password"]  # local development default

    obj.set_password(password)
    obj.full_name = u["full_name"]
    obj.role = u["role"]
    obj.user_type = u["user_type"]
    obj.is_staff = u["is_staff"]
    obj.is_superuser = u["is_superuser"]
    obj.save()
    print(f"  [CREATED] {u['username']} | role={u['role']}")

if generated:
    print("\n  Generated one-time passwords (change them after first login):")
    for name, pw in generated:
        print(f"    {name}: {pw}")

print("="*55)
print("  All users ready.")
print("="*55 + "\n")
