from django.urls import include, path

from ai.views import metrics

urlpatterns = [path("metrics", metrics, name="metrics"), path("", include("portal.urls"))]
