from django.core.management.base import BaseCommand
from datetime import timedelta
from portal.models import Visita, timezone


class Command(BaseCommand):
    def handle(self, **kw):
        Visita.objects.filter(
            dia__lt=timezone.localdate() - timedelta(days=13)
        ).delete()
