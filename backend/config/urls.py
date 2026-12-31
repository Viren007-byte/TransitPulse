from django.contrib import admin
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from drf_spectacular.views import SpectacularAPIView,SpectacularSwaggerView
from pipeline import views
urlpatterns=[
    path("admin/",admin.site.urls),
    path("api/health/",views.Health.as_view()),
    path("api/auth/login/",views.Login.as_view()),
    path("api/auth/refresh/",TokenRefreshView.as_view()),
    path("api/trips/",views.Trips.as_view()),
    path("api/routes/",views.Routes.as_view()),
    path("api/pipeline/runs/",views.Runs.as_view()),
    path("api/pipeline/runs/<int:pk>/",views.RunDetail.as_view()),
    path("api/pipeline/upload/",views.Import.as_view()),
    path("api/pipeline/sample/",views.Sample.as_view()),
    path("api/analytics/",views.Analytics.as_view()),
    path("api/schema/",SpectacularAPIView.as_view(),name="schema"),
    path("api/docs/",SpectacularSwaggerView.as_view(url_name="schema"),name="swagger"),
]
