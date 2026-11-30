import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Создаёт суперпользователя из переменных окружения, если его ещё нет."

    def handle(self, *args, **options):
        password = os.getenv("DJANGO_SUPERUSER_PASSWORD", "").strip()
        if not password:
            self.stdout.write(self.style.WARNING("DJANGO_SUPERUSER_PASSWORD не задан — создание админа пропущено."))
            return

        username = os.getenv("DJANGO_SUPERUSER_USERNAME", "admin").strip()
        email = os.getenv("DJANGO_SUPERUSER_EMAIL", "admin@automaster17.by").strip()

        user_model = get_user_model()
        if user_model.objects.filter(username=username).exists():
            self.stdout.write(f"Суперпользователь «{username}» уже есть — пропуск.")
            return

        user_model.objects.create_superuser(username, email, password)
        self.stdout.write(self.style.SUCCESS(f"Суперпользователь «{username}» создан."))
