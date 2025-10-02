from django.contrib.auth import get_user_model
from user_management.models import Profile


def run():
    User = get_user_model()
    created_count = 0

    for user in User.objects.all():
        profile, created = Profile.objects.get_or_create(user=user)
        if created:
            created_count += 1

    print(f"✅ Created {created_count} new Profile(s).")
