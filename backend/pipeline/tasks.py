from celery import shared_task
from django.conf import settings
from .etl import execute
from .models import PipelineRun

@shared_task
def process_run(run_id):
    execute(run_id)

@shared_task
def refresh_sample():
    if not settings.SAMPLE_FILE.is_file():
        return
    run = PipelineRun.objects.create(source="Scheduled demo refresh",format="csv",raw_data=settings.SAMPLE_FILE.read_text(encoding="utf-8"))
    execute(run.pk)
