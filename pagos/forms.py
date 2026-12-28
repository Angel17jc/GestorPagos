from django import forms

from comun.fechas import validar_fecha_pasada

from .models import Cobro, PagoTarjeta


class MovimientoForm(forms.ModelForm):
    class Meta:
        fields = ["fecha", "monto", "nota"]
        widgets = {"fecha": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def clean_fecha(self):
        validar_fecha_pasada(self.cleaned_data["fecha"])
        return self.cleaned_data["fecha"]


class PagoTarjetaForm(MovimientoForm):
    class Meta(MovimientoForm.Meta):
        model = PagoTarjeta
        fields = ["fecha", "monto", "cargos", "nota"]


class CobroForm(MovimientoForm):
    class Meta(MovimientoForm.Meta):
        model = Cobro
