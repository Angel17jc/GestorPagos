from django.shortcuts import render
from django.utils import timezone

from personas.models import Persona
from tarjetas.models import Tarjeta

from .resumen import resumir


def inicio(request):
    resumen = resumir(
        list(Tarjeta.objects.con_detalle()),
        list(Persona.objects.con_detalle()),
        timezone.localdate(),
    )
    return render(request, "panel/inicio.html", resumen)
