from django import forms

from .ciclos import calcular_ciclo
from .models import EstadoDeCuenta, Tarjeta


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

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.dueno = usuario

    def clean_alias(self):
        alias = self.cleaned_data["alias"]
        # Django no comprueba aquí la restricción de la base: incluye al dueño, que no se edita.
        otras = Tarjeta.objects.de(self.instance.dueno).exclude(pk=self.instance.pk)
        if otras.filter(alias__iexact=alias).exists():
            raise forms.ValidationError("Ya tienes una tarjeta con ese alias, activa o archivada.")
        return alias


class EstadoDeCuentaForm(forms.ModelForm):
    class Meta:
        model = EstadoDeCuenta
        fields = ["fecha_corte", "fecha_pago", "minimo", "total"]
        widgets = {
            campo: forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
            for campo in ("fecha_corte", "fecha_pago")
        }

    def clean_fecha_corte(self):
        corte = self.cleaned_data["fecha_corte"]
        # Si no se tocó, se respeta aunque después haya cambiado el día de corte de la tarjeta.
        if "fecha_corte" in self.changed_data:
            tarjeta = self.instance.tarjeta
            calculado = calcular_ciclo(
                self.instance.periodo, tarjeta.dia_corte, tarjeta.dia_pago
            ).corte
            if abs(corte - calculado) > EstadoDeCuenta.MARGEN_CORTE:
                raise forms.ValidationError(
                    f"Debe estar a {EstadoDeCuenta.MARGEN_CORTE.days} días o menos "
                    f"del corte habitual ({calculado:%d/%m/%Y})."
                )
        return corte

    def clean(self):
        datos = super().clean()
        corte, pago = datos.get("fecha_corte"), datos.get("fecha_pago")
        if corte and pago:
            if pago <= corte:
                self.add_error("fecha_pago", "El pago debe ser posterior al corte.")
            elif pago - corte > EstadoDeCuenta.MAXIMO_PARA_PAGAR:
                self.add_error("fecha_pago", "Está a más de 60 días del corte. Revisa la fecha.")
        minimo, total = datos.get("minimo"), datos.get("total")
        if minimo is not None and total is not None and minimo > total:
            self.add_error("minimo", "El mínimo no puede superar el total.")
        return datos
