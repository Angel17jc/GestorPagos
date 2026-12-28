from django.contrib import admin

from .models import Tarjeta


@admin.register(Tarjeta)
class TarjetaAdmin(admin.ModelAdmin):
    list_display = ["alias", "banco", "cupo", "dia_corte", "dia_pago", "archivada_en"]
    list_filter = ["banco"]
