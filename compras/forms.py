from datetime import date

from django import forms
from django.db.models import Q
from django.utils import timezone

from personas.models import Persona
from tarjetas.models import Tarjeta

from .models import Compra
from .reparto import CENTAVO

FECHA_MINIMA = date(2000, 1, 1)


class CompraForm(forms.ModelForm):
    class Meta:
        model = Compra
        fields = [
            "descripcion",
            "tarjeta",
            "persona",
            "fecha",
            "monto",
            "num_cuotas",
            "valor_cuota",
            "cuotas_pagadas",
            "cuotas_reembolsadas",
        ]
        widgets = {"fecha": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo las activas, más la que ya tuviera la compra aunque se haya archivado.
        for campo, modelo in (("tarjeta", Tarjeta), ("persona", Persona)):
            actual = getattr(self.instance, f"{campo}_id")
            self.fields[campo].queryset = modelo.objects.filter(
                Q(archivada_en__isnull=True) | Q(pk=actual)
            )
        self.fields["persona"].empty_label = "Yo"

    def clean_fecha(self):
        fecha = self.cleaned_data["fecha"]
        if not FECHA_MINIMA <= fecha <= timezone.localdate():
            raise forms.ValidationError("La fecha no puede ser futura ni anterior al año 2000.")
        return fecha

    def clean(self):
        datos = super().clean()
        monto, cuotas = datos.get("monto"), datos.get("num_cuotas")
        if monto and cuotas:
            valor = datos.get("valor_cuota")
            if valor is None and monto < CENTAVO * cuotas:
                self.add_error("num_cuotas", "Son demasiadas cuotas para ese precio.")
            elif valor is not None and valor * cuotas < monto:
                self.add_error(
                    "valor_cuota",
                    "Las cuotas suman menos que el precio. Si no hay intereses, déjalo vacío.",
                )
        if cuotas:
            for campo in ("cuotas_pagadas", "cuotas_reembolsadas"):
                if (datos.get(campo) or 0) > cuotas:
                    self.add_error(campo, f"La compra solo tiene {cuotas} cuotas.")
        if datos.get("cuotas_reembolsadas") and not datos.get("persona"):
            self.add_error("cuotas_reembolsadas", "Indica qué familiar hizo la compra.")
        return datos

    def save(self, commit=True):
        compra = super().save(commit=False)
        if commit:
            compra.guardar_con_cuotas()
        return compra
