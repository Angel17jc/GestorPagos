from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView

from comun.vistas import FormularioDelUsuario

from .forms import PersonaForm, PlantillaForm, RecordatorioForm
from .mensajes import CAMPOS, PLANTILLA, enlace, redactar
from .models import Persona


def lista(request):
    return render(
        request,
        "personas/lista.html",
        {
            "personas": Persona.objects.de(request.user).activas().con_detalle(),
            "archivadas": Persona.objects.de(request.user).archivadas(),
        },
    )


class Crear(FormularioDelUsuario, SuccessMessageMixin, CreateView):
    model = Persona
    form_class = PersonaForm
    template_name = "personas/formulario.html"
    success_url = reverse_lazy("personas:lista")
    success_message = "Agregaste a %(nombre)s."


class Editar(FormularioDelUsuario, SuccessMessageMixin, UpdateView):
    model = Persona
    form_class = PersonaForm
    template_name = "personas/formulario.html"
    success_url = reverse_lazy("personas:lista")
    success_message = "Cambios guardados en %(nombre)s."


@require_POST
def archivar(request, pk):
    persona = get_object_or_404(Persona.objects.de(request.user), pk=pk)
    persona.archivar()
    messages.success(request, f"Archivaste a {persona}.")
    return redirect("personas:lista")


@require_POST
def restaurar(request, pk):
    persona = get_object_or_404(Persona.objects.de(request.user), pk=pk)
    persona.restaurar()
    messages.success(request, f"Restauraste a {persona}.")
    return redirect("personas:lista")


def recordar(request, pk):
    """Muestra el mensaje para revisarlo y, al confirmar, abre WhatsApp con él escrito."""
    persona = get_object_or_404(Persona.objects.de(request.user).con_detalle(), pk=pk)
    if not persona.whatsapp:
        messages.warning(request, f"Agrega el WhatsApp de {persona} para poder escribirle.")
        return redirect("personas:editar", pk=pk)
    cobro = persona.cobro
    if cobro is None:
        messages.info(request, f"{persona} no te debe nada.")
        return redirect("personas:lista")
    texto = redactar(
        request.user.mensaje_cobro or PLANTILLA, persona.nombre, cobro, timezone.localdate()
    )
    form = RecordatorioForm(request.POST or None, initial={"mensaje": texto})
    if request.method == "POST" and form.is_valid():
        persona.recordada_en = timezone.now()
        persona.save(update_fields=["recordada_en"])
        return redirect(enlace(persona.whatsapp, form.cleaned_data["mensaje"]))
    return render(
        request, "personas/recordar.html", {"persona": persona, "cobro": cobro, "form": form}
    )


def editar_mensaje(request):
    form = PlantillaForm(
        request.POST or None,
        instance=request.user,
        initial={"mensaje_cobro": request.user.mensaje_cobro or PLANTILLA},
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Mensaje de cobro guardado.")
        return redirect("personas:lista")
    return render(request, "personas/mensaje.html", {"form": form, "campos": CAMPOS})
