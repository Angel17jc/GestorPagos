from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("", views.cuenta, name="cuenta"),
    path("invitaciones/", views.invitaciones, name="invitaciones"),
    path("invitaciones/<int:pk>/anular/", views.anular_invitacion, name="anular_invitacion"),
    path("invitacion/<str:clave>/", views.aceptar, name="aceptar"),
]
