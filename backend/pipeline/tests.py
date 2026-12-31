from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from .models import Trip,PipelineRun
from .etl import execute
import json

HEADER="trip_id,service_date,route,vehicle,passengers,delay_minutes,distance_km,fare_inr\n"
ROW="ABC,2026-12-01, HarBour loop ,BUS-1,12,5,12.50,240.00\n"
class PipelineTests(TestCase):
    def setUp(self):
        self.client=APIClient()
        self.user=get_user_model().objects.create_user("test",password="strong-password-123")
    def login(self):
        r=self.client.post("/api/auth/login/",{"username":"test","password":"strong-password-123"},format="json")
        self.assertEqual(r.status_code,200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["access"])
        return r.data
    def upload(self,text,name="trips.csv"):
        return self.client.post("/api/pipeline/upload/",{"file":SimpleUploadedFile(name,text.encode())},format="multipart")
    def test_auth_required(self):
        self.assertEqual(self.client.get("/api/trips/").status_code,401)
        self.assertEqual(self.client.get("/api/health/").status_code,200)
    def test_upload_and_analytics(self):
        self.login()
        r=self.upload(HEADER+ROW)
        self.assertEqual(r.status_code,202)
        self.assertEqual(r.data["status"],"completed")
        self.assertEqual(r.data["rows_loaded"],1)
        self.assertEqual(Trip.objects.get().route,"HARBOUR LOOP")
        a=self.client.get("/api/analytics/").data
        self.assertEqual((a["trips"],a["passengers"],a["revenue_inr"],a["on_time_pct"]),(1,12,240.0,100.0))
    def test_validation_and_duplicate(self):
        self.login()
        r=self.upload(HEADER+ROW+ROW+"BAD,2026-12-01,R1,BUS-1,-4,0,10,100\n")
        self.assertEqual((r.data["rows_received"],r.data["rows_loaded"],r.data["rows_rejected"],r.data["rows_duplicate"]),(3,1,1,1))
        self.assertEqual(Trip.objects.count(),1)
        self.assertEqual(len(r.data["errors"]),1)
    def test_rerun_upserts_existing(self):
        self.login()
        self.upload(HEADER+ROW)
        self.upload(HEADER+ROW.replace(",12,5,",",20,5,"))
        self.assertEqual(Trip.objects.count(),1)
        self.assertEqual(Trip.objects.get().passengers,20)
    def test_invalid_format_and_missing_columns(self):
        self.login()
        self.assertEqual(self.upload("bad","foo.txt").status_code,400)
        r=self.upload("bad,header\nfoo,bar\n")
        self.assertEqual(r.data["status"],"failed")
        self.assertEqual(Trip.objects.count(),0)
        self.assertEqual(PipelineRun.objects.get().raw_data,"")
    def test_json_and_filter(self):
        self.login()
        r=self.upload(json.dumps([dict(trip_id="J1",service_date="2026-12-03",route="Airport",vehicle="B1",passengers=30,delay_minutes=8,distance_km=15,fare_inr=900)]),"trips.json")
        self.assertEqual(r.data["rows_loaded"],1)
        self.assertEqual(self.client.get("/api/trips/?route=airport").data["count"],1)
        self.assertEqual(self.client.get("/api/trips/?start=2026-12-04").data["count"],0)
        self.assertEqual(self.client.get("/api/trips/?start=not-a-date").status_code,400)
    def test_claim_prevents_repeat(self):
        self.login()
        r=self.upload(HEADER+ROW)
        execute(r.data["id"])
        self.assertEqual(Trip.objects.count(),1)
    def test_refresh(self):
        t=self.login()
        r=self.client.post("/api/auth/refresh/",{"refresh":t["refresh"]},format="json")
        self.assertEqual(r.status_code,200)
        self.assertIn("access",r.data)
    def test_sample(self):
        self.login()
        r=self.client.post("/api/pipeline/sample/")
        self.assertEqual(r.status_code,202)
        self.assertEqual(r.data["rows_loaded"],540)
        self.assertEqual(Trip.objects.count(),540)
    def test_run_history_does_not_expose_payload(self):
        self.login()
        r=self.upload(HEADER+ROW)
        self.assertNotIn("raw_data",r.data)
        self.assertNotIn("raw_data",self.client.get(f"/api/pipeline/runs/{r.data['id']}/").data)
