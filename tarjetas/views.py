from datetime import date

from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView

from comun.vistas import FormularioDelUsuario

from .ciclos import sumar_meses
from .forms import EstadoDeCuentaForm, TarjetaForm
from .models import EstadoDeCuenta, Tarjeta

CORTES_ANTERIORES = 6


def lista(request):
    return render(
        request,
        "tarjetas/lista.html",
        {
            "tarjetas": Tarjeta.objects.de(request.user).activas().con_detalle(),
            "archivadas": Tarjeta.objects.de(request.user).archivadas(),
        },
    )


class Crear(FormularioDelUsuario, SuccessMessageMixin, CreateView):
    model = Tarjeta
    form_class = TarjetaForm
    template_name = "tarjetas/formulario.html"
    success_url = reverse_lazy("tarjetas:lista")
    success_message = "Tarjeta «%(alias)s» agregada."


class Editar(FormularioDelUsuario, SuccessMessageMixin, UpdateView):
    model = Tarjeta
    form_class = TarjetaForm
    template_name = "tarjetas/formulario.html"
    success_url = reverse_lazy("tarjetas:lista")
    success_message = "Cambios guardados en «%(alias)s»."


@require_POST
def archivar(request, pk):
    tarjeta = get_object_or_404(Tarjeta.objects.de(request.user), pk=pk)
    tarjeta.archivar()
    messages.success(request, f"Tarjeta «{tarjeta}» archivada.")
    return redirect("tarjetas:lista")


@require_POST
def restaurar(request, pk):
    tarjeta = get_object_or_404(Tarjeta.objects.de(request.user), pk=pk)
    tarjeta.restaurar()
    messages.success(request, f"Tarjeta «{tarjeta}» restaurada.")
    return redirect("tarjetas:lista")


def estados(request, pk):
    """El corte abierto, el que le sigue y los últimos cerrados."""
    tarjeta = get_object_or_404(Tarjeta.objects.de(request.user).con_detalle(), pk=pk)
    abierto = tarjeta.ciclo_abierto.periodo
    registrados = {estado.periodo: estado for estado in tarjeta.estados.all()}
    cuotas = tarjeta.cuotas_por_periodo()
    filas = [
        {
            "ciclo": ciclo,
            "cuotas": cuotas.get(ciclo.periodo, 0),
            "estado": registrados.get(ciclo.periodo),
            "etiqueta": {1: "próximo", 0: "abierto"}.get(meses, ""),
        }
        for meses in range(1, -CORTES_ANTERIORES - 1, -1)
        for ciclo in [tarjeta.ciclo(sumar_meses(abierto, meses))]
    ]
    return render(request, "tarjetas/estados.html", {"tarjeta": tarjeta, "filas": filas})


def editar_estado(request, pk, anio, mes):
    if not (2000 <= anio <= 2100 and 1 <= mes <= 12):
        raise Http404
    tarjeta = get_object_or_404(Tarjeta.objects.de(request.user), pk=pk)
    periodo = date(anio, mes, 1)
    estado = tarjeta.estados.filter(periodo=periodo).first()
    if estado is None:
        ciclo = tarjeta.ciclo(periodo)
        estado = EstadoDeCuenta(
            tarjeta=tarjeta, periodo=periodo, fecha_corte=ciclo.corte, fecha_pago=ciclo.pago
        )
    form = EstadoDeCuentaForm(request.POST or None, instance=estado)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Estado de cuenta guardado.")
        return redirect("tarjetas:estados", pk=pk)
    return render(request, "tarjetas/estado_formulario.html", {"tarjeta": tarjeta, "form": form})
