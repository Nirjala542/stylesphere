from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from store.models import Profile

class Command(BaseCommand):
    help = 'Creates Profile objects for existing users who don\'t have one.'

    def handle(self, *args, **kwargs):
        users_without_profile = User.objects.filter(profile__isnull=True)
        count = users_without_profile.count()

        if count == 0:
            self.stdout.write(self.style.SUCCESS('No users without a profile found.'))
            return

        self.stdout.write(f'Found {count} users without a profile. Creating profiles...')

        for user in users_without_profile:
            Profile.objects.create(user=user)
            self.stdout.write(self.style.SUCCESS(f'Successfully created profile for user: {user.username}'))

        self.stdout.write(self.style.SUCCESS('All missing profiles created successfully!'))
