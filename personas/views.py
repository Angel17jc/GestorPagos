from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView

from .forms import PersonaForm
from .models import Persona


def lista(request):
    return render(
        request,
        "personas/lista.html",
        {
            "personas": Persona.objects.activas().con_detalle(),
            "archivadas": Persona.objects.archivadas(),
        },
    )


class Crear(SuccessMessageMixin, CreateView):
    model = Persona
    form_class = PersonaForm
    template_name = "personas/formulario.html"
    success_url = reverse_lazy("personas:lista")
    success_message = "Agregaste a %(nombre)s."


class Editar(SuccessMessageMixin, UpdateView):
    model = Persona
    form_class = PersonaForm
    template_name = "personas/formulario.html"
    success_url = reverse_lazy("personas:lista")
    success_message = "Cambios guardados en %(nombre)s."


@require_POST
def archivar(request, pk):
    persona = get_object_or_404(Persona, pk=pk)
    persona.archivar()
    messages.success(request, f"Archivaste a {persona}.")
    return redirect("personas:lista")


@require_POST
def restaurar(request, pk):
    persona = get_object_or_404(Persona, pk=pk)
    persona.restaurar()
    messages.success(request, f"Restauraste a {persona}.")
    return redirect("personas:lista")
