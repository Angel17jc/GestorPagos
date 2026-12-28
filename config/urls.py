from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cuenta/", include("cuentas.urls")),
    path("cuenta/", include("allauth.account.urls")),
    path("cuenta/2fa/", include("allauth.mfa.urls")),
    path("cuenta/sesiones/", include("allauth.usersessions.urls")),
    path("compras/", include("compras.urls")),
    path("familiares/", include("personas.urls")),
    path("pagos/", include("pagos.urls")),
    path("tarjetas/", include("tarjetas.urls")),
    path("", include("panel.urls")),
]
