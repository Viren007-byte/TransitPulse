from django.contrib import admin
from .models import Trip,PipelineRun
@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display=["trip_id","service_date","route","passengers","delay_minutes"]
    list_filter=["route","service_date"]
    search_fields=["trip_id","route","vehicle"]
@admin.register(PipelineRun)
class RunAdmin(admin.ModelAdmin):
    list_display=["id","source","status","rows_loaded","rows_rejected","created_at"]
    list_filter=["status","format"]
    exclude=["raw_data"]
    readonly_fields=["status","rows_received","rows_loaded","rows_rejected","rows_duplicate","errors","finished_at"]
    def has_add_permission(self,request): return False
