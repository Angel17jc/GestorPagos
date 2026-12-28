from django.urls import path

from . import views

app_name = "personas"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("nueva/", views.Crear.as_view(), name="crear"),
    path("mensaje/", views.editar_mensaje, name="mensaje"),
    path("<int:pk>/recordar/", views.recordar, name="recordar"),
    path("<int:pk>/editar/", views.Editar.as_view(), name="editar"),
    path("<int:pk>/archivar/", views.archivar, name="archivar"),
    path("<int:pk>/restaurar/", views.restaurar, name="restaurar"),
]
