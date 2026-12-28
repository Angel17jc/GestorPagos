from datetime import date

from django.core.exceptions import ValidationError
from django.utils import timezone

FECHA_MINIMA = date(2000, 1, 1)


def validar_fecha_pasada(fecha):
    if not FECHA_MINIMA <= fecha <= timezone.localdate():
        raise ValidationError("La fecha no puede ser futura ni anterior al año 2000.")
