from django.urls import path

from . import views

app_name = "compras"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("nueva/", views.Crear.as_view(), name="crear"),
    path("<int:pk>/", views.Detalle.as_view(), name="detalle"),
    path("<int:pk>/editar/", views.Editar.as_view(), name="editar"),
    path("<int:pk>/borrar/", views.Borrar.as_view(), name="borrar"),
]
