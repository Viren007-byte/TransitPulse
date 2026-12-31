from datetime import date
from django.conf import settings
from django.db.models import Count,Sum,Avg,Q
from django.utils import timezone
from rest_framework import generics,status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser,FormParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from drf_spectacular.utils import extend_schema,OpenApiParameter
from .models import Trip,PipelineRun
from .serializers import TripSerializer,RunSerializer,UploadSerializer,AnalyticsSerializer
from .tasks import process_run

filters=[OpenApiParameter("route",str),OpenApiParameter("start",str),OpenApiParameter("end",str),OpenApiParameter("search",str)]
def filtered(params):
    qs=Trip.objects.all()
    if params.get("route"): qs=qs.filter(route__iexact=params["route"])
    for key,op in [("start","gte"),("end","lte")]:
        if params.get(key):
            try: qs=qs.filter(**{"service_date__"+op:date.fromisoformat(params[key])})
            except ValueError: raise ValidationError({key:"Use YYYY-MM-DD."})
    if params.get("search"):
        qs=qs.filter(Q(trip_id__icontains=params["search"])|Q(vehicle__icontains=params["search"])|Q(route__icontains=params["search"]))
    return qs

class Login(TokenObtainPairView):
    throttle_classes=[ScopedRateThrottle]
    throttle_scope="login"

class Health(APIView):
    permission_classes=[AllowAny]
    @extend_schema(responses={200:dict})
    def get(self,request): return Response({"status":"ok"})

class Trips(generics.ListAPIView):
    serializer_class=TripSerializer
    @extend_schema(parameters=filters)
    def get(self,*args,**kwargs): return super().get(*args,**kwargs)
    def get_queryset(self): return filtered(self.request.query_params)

class Routes(APIView):
    @extend_schema(responses={200:dict})
    def get(self,request):
        return Response({"routes":list(Trip.objects.order_by("route").values_list("route",flat=True).distinct())})

class Runs(generics.ListAPIView):
    serializer_class=RunSerializer
    queryset=PipelineRun.objects.all()

class RunDetail(generics.RetrieveAPIView):
    serializer_class=RunSerializer
    queryset=PipelineRun.objects.all()

def dispatch(run):
    try:
        process_run.delay(run.pk)
    except Exception:
        PipelineRun.objects.filter(pk=run.pk,status="queued").update(status="failed",
            errors=["Unable to start worker. Check Redis/Celery configuration."], raw_data="",finished_at=timezone.now())
    run.refresh_from_db()
    return Response(RunSerializer(run).data,status=status.HTTP_202_ACCEPTED)

class Import(APIView):
    throttle_classes=[ScopedRateThrottle]
    throttle_scope="import"
    parser_classes=[MultiPartParser,FormParser]
    @extend_schema(request=UploadSerializer,responses={202:RunSerializer})
    def post(self,request):
        serializer=UploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        file=serializer.validated_data["file"]
        try: raw=file.read().decode("utf-8-sig")
        except UnicodeDecodeError: raise ValidationError({"file":"Use UTF-8 encoding."})
        run=PipelineRun.objects.create(source=file.name[:180],format=file.name.rsplit(".",1)[-1].lower(),
            raw_data=raw,created_by=request.user)
        return dispatch(run)

class Sample(APIView):
    throttle_classes=[ScopedRateThrottle]
    throttle_scope="import"
    @extend_schema(request=None,responses={202:RunSerializer})
    def post(self,request):
        if not settings.SAMPLE_FILE.is_file():
            return Response({"detail":"Sample file missing."},status=404)
        run=PipelineRun.objects.create(source="Built-in sample",format="csv",raw_data=settings.SAMPLE_FILE.read_text(encoding="utf-8"),created_by=request.user)
        return dispatch(run)

class Analytics(APIView):
    @extend_schema(parameters=filters,responses=AnalyticsSerializer)
    def get(self,request):
        qs=filtered(request.query_params)
        totals=qs.aggregate(trips=Count("id"),passengers=Sum("passengers"),revenue=Sum("fare_inr"),delay=Avg("delay_minutes"),ontime=Count("id",filter=Q(delay_minutes__lte=5)))
        dates=list(qs.values("service_date").annotate(passengers=Sum("passengers"),trips=Count("id")).order_by("-service_date")[:60])
        dates.reverse()
        routes=list(qs.values("route").annotate(trips=Count("id"),passengers=Sum("passengers"),avg_delay=Avg("delay_minutes")).order_by("-passengers","route")[:20])
        for r in routes: r["avg_delay"]=round(r["avg_delay"],1)
        return Response({"trips":totals["trips"],"passengers":totals["passengers"] or 0,
            "revenue_inr":float(totals["revenue"] or 0),"avg_delay":round(totals["delay"] or 0,1),
            "on_time_pct":round(100*totals["ontime"]/totals["trips"],1) if totals["trips"] else 0,
            "by_date":dates,"by_route":routes})
