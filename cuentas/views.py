from functools import wraps

from allauth.mfa.utils import is_mfa_enabled
from django.contrib import admin, messages
from django.contrib.auth.decorators import login_not_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import CrearCuentaForm, InvitacionForm
from .models import Invitacion


def solo_administracion(vista):
    """Las mismas condiciones que el panel: permiso y verificación en dos pasos."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not admin.site.has_permission(request):
            raise Http404
        return vista(request, *args, **kwargs)

    return envoltura


def cuenta(request):
    return render(
        request,
        "cuentas/cuenta.html",
        {
            "dos_pasos": is_mfa_enabled(request.user),
            "administra": admin.site.has_permission(request),
        },
    )


@solo_administracion
def invitaciones(request):
    form = InvitacionForm(request.POST or None)
    contexto = {}
    if request.method == "POST" and form.is_valid():
        invitacion, clave = Invitacion.crear(form.cleaned_data["para"], request.user)
        contexto = {
            "nueva": invitacion,
            "enlace": request.build_absolute_uri(reverse("cuentas:aceptar", args=[clave])),
        }
        form = InvitacionForm()
    vigentes = Invitacion.objects.vigentes()
    return render(
        request, "cuentas/invitaciones.html", {"form": form, "invitaciones": vigentes} | contexto
    )


@require_POST
@solo_administracion
def anular_invitacion(request, pk):
    get_object_or_404(Invitacion.objects.vigentes(), pk=pk).delete()
    messages.success(request, "Invitación anulada.")
    return redirect("cuentas:invitaciones")


@never_cache
@login_not_required
@transaction.atomic
def aceptar(request, clave):
    if request.user.is_authenticated:
        return redirect("inicio")
    # Bloqueada hasta terminar: dos envíos a la vez no pueden crear dos cuentas.
    invitacion = Invitacion.objects.con_clave(clave).select_for_update().first()
    if invitacion is None:
        return render(request, "cuentas/invitacion_no_valida.html", status=404)
    form = CrearCuentaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        invitacion.usada_en = timezone.now()
        invitacion.save(update_fields=["usada_en"])
        messages.success(
            request, "Cuenta creada. Entra y activa la verificación en dos pasos en Cuenta."
        )
        return redirect("account_login")
    return render(request, "cuentas/aceptar.html", {"form": form})
