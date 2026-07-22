import json
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User

class Command(BaseCommand):
    help = "Import users from users.json, updating existing ones instead of failing on duplicates"

    def handle(self, *args, **options):
        with open("users.json", "r", encoding="utf-8") as f:
            data = json.load(f)

        for entry in data:
            fields = entry["fields"]
            username = fields["username"]

            user, created = User.objects.update_or_create(
                username=username,
                defaults={
                    "password": fields["password"],
                    "email": fields["email"],
                    "first_name": fields["first_name"],
                    "last_name": fields["last_name"],
                    "is_staff": fields["is_staff"],
                    "is_active": fields["is_active"],
                    "is_superuser": fields["is_superuser"],
                }
            )

            action = "Created" if created else "Updated"
            self.stdout.write(self.style.SUCCESS(f"{action} user: {username}"))