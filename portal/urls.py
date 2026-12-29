from django.urls import path

from portal import administration_views, views

urlpatterns = [
    path("administration/", administration_views.incident_list, name="administration_list"),
    path("administration/incidents/<int:incident_id>/", administration_views.incident_detail, name="administration_detail"),
    path(
        "administration/incidents/<int:incident_id>/visit/",
        administration_views.schedule_visit,
        name="administration_visit",
    ),
    path(
        "administration/incidents/<int:incident_id>/report/",
        administration_views.load_report,
        name="administration_report",
    ),
    path(
        "administration/incidents/<int:incident_id>/investigate/",
        administration_views.investigate,
        name="administration_investigate",
    ),
    path("administration/incidents/<int:incident_id>/decide/", administration_views.decide, name="administration_decide"),
    path(
        "administration/incidents/<int:incident_id>/actions/<str:action>/",
        administration_views.move,
        name="administration_move",
    ),
    path("units/<str:unit>/", views.incident_list, name="incident_list"),
    path("units/<str:unit>/incidents/<int:incident_id>/", views.incident_detail, name="incident_detail"),
    path("units/<str:unit>/incidents/<int:incident_id>/reply/", views.reply, name="reply"),
    path("units/<str:unit>/incidents/<int:incident_id>/pay/", views.pay, name="pay"),
    path("units/<str:unit>/incidents/<int:incident_id>/accept/", views.accept_repair, name="accept_repair"),
    path("units/<str:unit>/incidents/<int:incident_id>/disagree/", views.disagree, name="disagree"),
]
