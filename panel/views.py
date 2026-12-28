from django.shortcuts import render

from tarjetas.models import Tarjeta


def inicio(request):
    return render(
        request,
        "panel/inicio.html",
        {"tarjetas": Tarjeta.objects.activas().prefetch_related("estados", "compras__cuotas")},
    )
