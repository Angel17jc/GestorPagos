from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from personas.models import Persona
from tarjetas.models import Tarjeta

from .forms import CobroForm, PagoTarjetaForm
from .models import Cobro, PagoTarjeta

TIPOS = {"tarjeta": PagoTarjeta, "cobro": Cobro}


def lista(request):
    """Pagos y cobros juntos, del más reciente al más antiguo."""
    movimientos = [
        {"tipo": tipo, "movimiento": movimiento}
        for tipo, consulta in (
            ("tarjeta", PagoTarjeta.objects.de(request.user).select_related("tarjeta")),
            ("cobro", Cobro.objects.de(request.user).select_related("persona")),
        )
        for movimiento in consulta
    ]
    movimientos.sort(key=lambda m: (m["movimiento"].fecha, m["movimiento"].creado_en), reverse=True)
    return render(request, "pagos/lista.html", {"movimientos": movimientos})


def _registrar(request, form_class, relacion, deudor, contexto):
    form = form_class(
        request.POST or None,
        instance=form_class.Meta.model(**{relacion: deudor}),
        initial={"fecha": timezone.localdate()},
    )
    if request.method == "POST" and form.is_valid():
        messages.success(request, f"{form.save()} registrado.")
        return redirect("pagos:lista")
    return render(request, "pagos/formulario.html", {"form": form, "deudor": deudor} | contexto)


def pagar_tarjeta(request, pk):
    tarjeta = get_object_or_404(Tarjeta.objects.de(request.user).con_detalle(), pk=pk)
    contexto = {"titulo": f"Pago a {tarjeta}", "volver": "tarjetas:lista"}
    return _registrar(request, PagoTarjetaForm, "tarjeta", tarjeta, contexto)


def cobrar_persona(request, pk):
    persona = get_object_or_404(Persona.objects.de(request.user).con_detalle(), pk=pk)
    contexto = {"titulo": f"Cobro a {persona}", "volver": "personas:lista"}
    return _registrar(request, CobroForm, "persona", persona, contexto)


def _movimiento(usuario, tipo, pk):
    if tipo not in TIPOS:
        raise Http404
    return get_object_or_404(TIPOS[tipo].objects.de(usuario), pk=pk)


@require_POST
def anular(request, tipo, pk):
    movimiento = _movimiento(request.user, tipo, pk)
    movimiento.anular()
    messages.success(request, f"{movimiento} anulado. Los saldos volvieron a como estaban.")
    return redirect("pagos:lista")


@require_POST
def reactivar(request, tipo, pk):
    movimiento = _movimiento(request.user, tipo, pk)
    movimiento.reactivar()
    messages.success(request, f"{movimiento} reactivado.")
    return redirect("pagos:lista")
