from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView

from .forms import TarjetaForm
from .models import Tarjeta


def lista(request):
    return render(
        request,
        "tarjetas/lista.html",
        {
            "tarjetas": Tarjeta.objects.activas(),
            "archivadas": Tarjeta.objects.archivadas(),
        },
    )


class Crear(SuccessMessageMixin, CreateView):
    model = Tarjeta
    form_class = TarjetaForm
    template_name = "tarjetas/formulario.html"
    success_url = reverse_lazy("tarjetas:lista")
    success_message = "Tarjeta «%(alias)s» agregada."


class Editar(SuccessMessageMixin, UpdateView):
    model = Tarjeta
    form_class = TarjetaForm
    template_name = "tarjetas/formulario.html"
    success_url = reverse_lazy("tarjetas:lista")
    success_message = "Cambios guardados en «%(alias)s»."


@require_POST
def archivar(request, pk):
    tarjeta = get_object_or_404(Tarjeta, pk=pk)
    tarjeta.archivar()
    messages.success(request, f"Tarjeta «{tarjeta}» archivada.")
    return redirect("tarjetas:lista")


@require_POST
def restaurar(request, pk):
    tarjeta = get_object_or_404(Tarjeta, pk=pk)
    tarjeta.restaurar()
    messages.success(request, f"Tarjeta «{tarjeta}» restaurada.")
    return redirect("tarjetas:lista")
