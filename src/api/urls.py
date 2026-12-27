from django.urls import path

from api import views

urlpatterns = [
    path("forecast/", views.previsione, name="api_previsione"),
]
