from django.urls import path

from web import views

urlpatterns = [
    path("", views.cerca_localita, name="home"),
    path("cerca", views.cerca_localita, name="cerca_localita"),
    path("previsione", views.previsione, name="previsione"),
    path("affidabilita", views.affidabilita, name="affidabilita"),
]
