from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.reports_index, name="index"),
    path("export/<str:report_type>.csv", views.export_csv, name="export"),
]
