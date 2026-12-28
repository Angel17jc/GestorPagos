from django.urls import path

from . import views

app_name = "tarjetas"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("nueva/", views.Crear.as_view(), name="crear"),
    path("<int:pk>/editar/", views.Editar.as_view(), name="editar"),
    path("<int:pk>/archivar/", views.archivar, name="archivar"),
    path("<int:pk>/restaurar/", views.restaurar, name="restaurar"),
    path("<int:pk>/estados/", views.estados, name="estados"),
    path("<int:pk>/estados/<int:anio>/<int:mes>/", views.editar_estado, name="editar_estado"),
]
