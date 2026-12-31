from django.db import models
from django.conf import settings

class Trip(models.Model):
    trip_id = models.CharField(max_length=64, unique=True)
    service_date = models.DateField(db_index=True)
    route = models.CharField(max_length=80, db_index=True)
    vehicle = models.CharField(max_length=30)
    passengers = models.PositiveIntegerField()
    delay_minutes = models.PositiveIntegerField()
    distance_km = models.DecimalField(max_digits=8,decimal_places=2)
    fare_inr = models.DecimalField(max_digits=9,decimal_places=2)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-service_date","trip_id"]
        indexes = [models.Index(fields=["route","service_date"])]
    def __str__(self):
        return self.trip_id

class PipelineRun(models.Model):
    STATUS = [(s,s) for s in ["queued","running","completed","failed"]]
    source = models.CharField(max_length=180)
    format = models.CharField(max_length=5,choices=[("csv","CSV"),("json","JSON")])
    raw_data = models.TextField(blank=True)
    status = models.CharField(max_length=12,choices=STATUS,default="queued",db_index=True)
    rows_received = models.PositiveIntegerField(default=0)
    rows_loaded = models.PositiveIntegerField(default=0)
    rows_rejected = models.PositiveIntegerField(default=0)
    rows_duplicate = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list,blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True,blank=True)
    class Meta:
        ordering = ["-created_at","-id"]
