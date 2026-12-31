"""Operator-only fetch from a trusted JSON API; never exposed as a web endpoint."""
from urllib.request import urlopen,Request
from urllib.parse import urlparse
from django.core.management.base import BaseCommand,CommandError
from pipeline.models import PipelineRun
from pipeline.etl import execute
class Command(BaseCommand):
    help="Fetch a trusted HTTPS JSON endpoint returning an array of trip objects."
    def add_arguments(self,p): p.add_argument("url")
    def handle(self,*args,**opts):
        url=opts["url"]
        parsed=urlparse(url)
        if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
            raise CommandError("Use a trusted HTTPS URL without embedded credentials.")
        try:
            with urlopen(Request(url,headers={"Accept":"application/json"}),timeout=20) as r:
                if urlparse(r.geturl()).scheme!="https":
                    raise ValueError("Non-HTTPS redirect rejected")
                data=r.read(2*1024*1024+1)
            if len(data)>2*1024*1024: raise ValueError("Response exceeds 2 MB")
            raw=data.decode("utf-8-sig")
        except Exception as e: raise CommandError(f"Fetch failed: {e}") from e
        run=PipelineRun.objects.create(source=f"API: {parsed.hostname}"[:180],format="json",raw_data=raw)
        execute(run.pk)
        run.refresh_from_db()
        if run.status!="completed": raise CommandError(str(run.errors))
        self.stdout.write(f"Loaded {run.rows_loaded}; rejected {run.rows_rejected}")
