from django.contrib import admin

from .models import EstadoDeCuenta, Tarjeta


@admin.register(Tarjeta)
class TarjetaAdmin(admin.ModelAdmin):
    list_display = ["alias", "banco", "cupo", "dia_corte", "dia_pago", "archivada_en"]
    list_filter = ["banco"]


@admin.register(EstadoDeCuenta)
class EstadoDeCuentaAdmin(admin.ModelAdmin):
    list_display = ["tarjeta", "periodo", "fecha_corte", "fecha_pago", "minimo", "total"]
    list_filter = ["tarjeta"]

    def has_add_permission(self, request):
        # El periodo no es editable: se crean desde la aplicación.
        return False
