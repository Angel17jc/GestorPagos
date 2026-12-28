import phonenumbers
from django.core.exceptions import ValidationError

PAIS = "EC"


def normalizar(texto):
    """Pasa un teléfono a formato internacional: 099 000 0000 -> +593990000000.

    Sin prefijo se entiende que es de Ecuador; los demás países necesitan el `+`.
    """
    try:
        numero = phonenumbers.parse(texto, PAIS)
    except phonenumbers.NumberParseException:
        numero = None
    if numero is None or not phonenumbers.is_valid_number(numero):
        raise ValidationError(
            "Ese teléfono no es válido. Ejemplos: 099 000 0000 o, si es de otro país, "
            "con su prefijo: +34 600 000 000."
        )
    return phonenumbers.format_number(numero, phonenumbers.PhoneNumberFormat.E164)


def legible(telefono):
    """+593990000000 -> +593 99 000 0000."""
    return phonenumbers.format_number(
        phonenumbers.parse(telefono), phonenumbers.PhoneNumberFormat.INTERNATIONAL
    )
