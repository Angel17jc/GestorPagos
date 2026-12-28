from allauth.mfa.models import Authenticator
from django.core.management.base import BaseCommand, CommandError

from cuentas.models import Usuario


class Command(BaseCommand):
    help = "Desactiva el 2FA de quien perdió el teléfono y los códigos de recuperación."

    def add_arguments(self, parser):
        parser.add_argument("usuario")

    def handle(self, *args, usuario, **options):
        try:
            cuenta = Usuario.objects.get(username=usuario)
        except Usuario.DoesNotExist as error:
            raise CommandError(f"No existe la cuenta «{usuario}».") from error
        borrados, _ = Authenticator.objects.filter(user=cuenta).delete()
        if not borrados:
            raise CommandError(f"«{usuario}» no tiene la verificación en dos pasos activada.")
        self.stdout.write(f"Verificación en dos pasos desactivada para «{usuario}».")
