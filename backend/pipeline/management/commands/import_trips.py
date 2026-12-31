from pathlib import Path
from django.core.management.base import BaseCommand,CommandError
from pipeline.models import PipelineRun
from pipeline.etl import execute
class Command(BaseCommand):
    help="Run the ETL pipeline on a local CSV or JSON file."
    def add_arguments(self,parser): parser.add_argument("file")
    def handle(self,*args,**opts):
        path=Path(opts["file"])
        fmt=path.suffix.lstrip(".").lower()
        if fmt not in {"csv","json"} or not path.is_file() or path.stat().st_size>2*1024*1024:
            raise CommandError("Choose an existing CSV/JSON file under 2 MB.")
        run=PipelineRun.objects.create(source=path.name[:180],format=fmt,raw_data=path.read_text(encoding="utf-8-sig"))
        execute(run.pk)
        run.refresh_from_db()
        if run.status!="completed": raise CommandError(str(run.errors))
        self.stdout.write(f"Loaded {run.rows_loaded}; rejected {run.rows_rejected}; duplicates {run.rows_duplicate}")
