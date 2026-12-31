"""Extract, validate/transform, and atomically upsert trip facts."""
from io import StringIO
from datetime import date
from decimal import Decimal, InvalidOperation
import json
import pandas as pd
from django.db import transaction
from django.utils import timezone
from .models import Trip, PipelineRun

FIELDS = ("trip_id","service_date","route","vehicle","passengers","delay_minutes","distance_km","fare_inr")
MAX_ROWS = 20000

def extract(text, fmt):
    if fmt == "csv":
        df = pd.read_csv(StringIO(text),dtype=str,keep_default_na=False)
    elif fmt == "json":
        records = json.loads(text)
        if not isinstance(records,list) or not all(isinstance(r,dict) for r in records):
            raise ValueError("JSON must be an array of objects.")
        df = pd.DataFrame(records)
    else:
        raise ValueError("Unsupported format.")
    df.columns = [str(c).strip().lower() for c in df.columns]
    if not df.columns.is_unique:
        raise ValueError("Duplicate column names after normalization.")
    missing = set(FIELDS) - set(df.columns)
    if missing:
        raise ValueError("Missing fields: " + ", ".join(sorted(missing)))
    if len(df) > MAX_ROWS:
        raise ValueError(f"Maximum {MAX_ROWS} rows per upload.")
    return df

def clean_row(row):
    def txt(key, limit):
        value = row[key]
        if pd.isna(value) or not isinstance(value,(str,int,float)):
            raise ValueError(f"{key} is missing or invalid")
        value = str(value).strip()
        if not value or len(value)>limit:
            raise ValueError(f"{key} is missing or too long")
        return value
    def integer(key, maximum):
        v = Decimal(str(row[key]).strip())
        if not v.is_finite() or v != v.to_integral_value() or not 0 <= v <= maximum:
            raise ValueError(f"{key} must be a whole number between 0 and {maximum}")
        return int(v)
    def decimal(key, maximum, positive=False):
        v = Decimal(str(row[key]).strip())
        if not v.is_finite() or not 0 <= v <= maximum or (positive and v==0):
            raise ValueError(f"{key} is outside the valid range")
        result = v.quantize(Decimal("0.01"))
        if positive and result <= 0:
            raise ValueError(f"{key} must be at least 0.01")
        return result
    return dict(trip_id=txt("trip_id",64).upper(),service_date=date.fromisoformat(txt("service_date",10)),
                route=" ".join(txt("route",80).split()).upper(),vehicle=txt("vehicle",30).upper(),
                passengers=integer("passengers",10000),delay_minutes=integer("delay_minutes",1440),
                distance_km=decimal("distance_km",Decimal("999999.99"),True),
                fare_inr=decimal("fare_inr",Decimal("9999999.99")))

def transform(df):
    records, errors, seen = [], [], set()
    rejected = duplicates = 0
    for i,row in enumerate(df[list(FIELDS)].to_dict("records"), start=1):
        try:
            cleaned = clean_row(row)
            key = cleaned["trip_id"]
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            records.append(cleaned)
        except (ValueError,TypeError,InvalidOperation) as exc:
            rejected += 1
            if len(errors)<20:
                errors.append(f"Record {i}: {str(exc)[:200]}")
    return records,rejected,duplicates,errors

def execute(run_id):
    # Claim a queued run atomically, so duplicate task deliveries do not reprocess it.
    if not PipelineRun.objects.filter(pk=run_id,status="queued").update(status="running"):
        return
    run = PipelineRun.objects.get(pk=run_id)
    try:
        df = extract(run.raw_data,run.format)
        records,rejected,duplicates,errors = transform(df)
        # Upsert against the unique trip ID; rerunning a file cannot inflate totals.
        with transaction.atomic():
            Trip.objects.bulk_create([Trip(**r) for r in records],update_conflicts=True,
                unique_fields=["trip_id"],update_fields=[f for f in FIELDS if f!="trip_id"]+["updated_at"],batch_size=500)
            PipelineRun.objects.filter(pk=run_id).update(status="completed",rows_received=len(df),
                rows_loaded=len(records),rows_rejected=rejected,rows_duplicate=duplicates,errors=errors,
                raw_data="",finished_at=timezone.now())
    except Exception as exc:
        PipelineRun.objects.filter(pk=run_id).update(status="failed",errors=[str(exc)[:300]],
            raw_data="",finished_at=timezone.now())
