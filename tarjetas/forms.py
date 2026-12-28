from django import forms

from .models import Tarjeta


class TarjetaForm(forms.ModelForm):
    class Meta:
        model = Tarjeta
        fields = [
            "alias",
            "banco",
            "cupo",
            "saldo_inicial",
            "dia_corte",
            "dia_pago",
            "avanza_al_facturar",
        ]
