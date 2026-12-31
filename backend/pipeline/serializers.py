from rest_framework import serializers
from .models import Trip,PipelineRun

class TripSerializer(serializers.ModelSerializer):
    class Meta:
        model=Trip
        fields=["trip_id","service_date","route","vehicle","passengers","delay_minutes","distance_km","fare_inr","updated_at"]

class RunSerializer(serializers.ModelSerializer):
    class Meta:
        model=PipelineRun
        exclude=["raw_data","created_by"]

class UploadSerializer(serializers.Serializer):
    file=serializers.FileField()
    def validate_file(self,file):
        ext=file.name.rsplit(".",1)[-1].lower()
        if ext not in {"csv","json"}:
            raise serializers.ValidationError("Upload a CSV or JSON file.")
        if file.size>2*1024*1024:
            raise serializers.ValidationError("File must be under 2 MB.")
        return file

class AnalyticsSerializer(serializers.Serializer):
    trips=serializers.IntegerField()
    passengers=serializers.IntegerField()
    revenue_inr=serializers.FloatField()
    avg_delay=serializers.FloatField()
    on_time_pct=serializers.FloatField()
    by_date=serializers.ListField(child=serializers.DictField())
    by_route=serializers.ListField(child=serializers.DictField())
