from allauth.mfa.utils import is_mfa_enabled
from django.contrib import admin, messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


class SitioAdmin(admin.AdminSite):
    """Panel que exige verificación en dos pasos y no tiene un login propio.

    El de Django se saltaría el segundo paso y el límite de intentos.
    """

    def has_permission(self, request):
        return super().has_permission(request) and is_mfa_enabled(request.user)

    def login(self, request, extra_context=None):
        if not request.user.is_authenticated:
            return redirect_to_login(request.GET.get("next") or request.get_full_path())
        if not super().has_permission(request):
            raise PermissionDenied
        if not self.has_permission(request):
            messages.warning(
                request, "Para administrar, activa antes la verificación en dos pasos."
            )
            return redirect("mfa_index")
        return redirect("admin:index")
