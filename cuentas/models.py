from django.contrib.auth.models import AbstractUser


class Usuario(AbstractUser):
    """Usuario propio desde el inicio: cambiarlo con datos ya creados es muy costoso."""

    class Meta(AbstractUser.Meta):
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
