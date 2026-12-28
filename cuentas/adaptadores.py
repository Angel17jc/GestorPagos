import base64
import hashlib

from allauth.account.adapter import DefaultAccountAdapter
from allauth.mfa.adapter import DefaultMFAAdapter
from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings


class CuentaAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        """Sin registro público: las cuentas se crean con una invitación."""
        return False


def _cifrador():
    # La primera clave cifra; las anteriores (SECRET_KEY_FALLBACKS) solo descifran.
    claves = [settings.SECRET_KEY, *settings.SECRET_KEY_FALLBACKS]
    return MultiFernet(
        Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"gestorpagos.2fa:" + c.encode()).digest()))
        for c in claves
    )


class DosPasosAdapter(DefaultMFAAdapter):
    """Cifra los secretos: una copia de la base de datos no basta para generar códigos."""

    def encrypt(self, text):
        return _cifrador().encrypt(text.encode()).decode()

    def decrypt(self, encrypted_text):
        return _cifrador().decrypt(encrypted_text.encode()).decode()
