import os
from django.core.management.base import BaseCommand,CommandError
from django.contrib.auth import get_user_model
from django.conf import settings
from pipeline.models import PipelineRun
from pipeline.etl import execute

class Command(BaseCommand):
    help="Create a local demo user and import bundled synthetic trips."
    def handle(self,*args,**opts):
        if not settings.DEBUG:
            raise CommandError("Demo seeding requires DJANGO_DEBUG=1.")
        User=get_user_model()
        user,created=User.objects.get_or_create(username="demo")
        if created:
            user.set_password(os.getenv("DEMO_PASSWORD","TransitPulse@2026"))
            user.save()
        run=PipelineRun.objects.create(source="Demo seed",format="csv",raw_data=settings.SAMPLE_FILE.read_text(encoding="utf-8"))
        execute(run.pk)
        run.refresh_from_db()
        if run.status!="completed":
            raise CommandError(str(run.errors))
        self.stdout.write(self.style.SUCCESS(f"Demo ready: {run.rows_loaded} trips loaded."))
