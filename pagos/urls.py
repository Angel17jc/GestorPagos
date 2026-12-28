from django.urls import path

from . import views

app_name = "pagos"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("tarjeta/<int:pk>/nuevo/", views.pagar_tarjeta, name="pagar_tarjeta"),
    path("familiar/<int:pk>/nuevo/", views.cobrar_persona, name="cobrar_persona"),
    path("<str:tipo>/<int:pk>/anular/", views.anular, name="anular"),
    path("<str:tipo>/<int:pk>/reactivar/", views.reactivar, name="reactivar"),
]
