from django.urls import path

from . import owner_views, staff_views, views

urlpatterns = [
    path("", views.home, name="home"),
    path("radicar/", views.report, name="report"),
    path("radicada/<str:code>/", views.report_done, name="report_done"),
    path("consultar/", views.track, name="track"),
    path("seguimiento/<str:code>/", views.track_detail, name="track_detail"),
    path("panel/", staff_views.queue, name="panel"),
    path("panel/caso/<str:code>/", staff_views.case_detail, name="case_detail"),
    path("panel/indicadores/", staff_views.dashboard, name="dashboard"),
    path("panel/exportar.csv", staff_views.export_csv, name="export_csv"),
    path("mis-casos/", owner_views.my_claims, name="my_claims"),
]
