"""Mensaje de cobro por WhatsApp. Solo prepara el texto y el enlace: lo envía la persona usuaria."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from django.core.exceptions import ValidationError
from django.template.defaultfilters import date as formatear_fecha
from django.template.defaultfilters import floatformat

MAXIMO = 2000
MAXIMO_DETALLE = 10

CAMPOS = {
    "nombre": "su nombre",
    "monto": "lo que te debe pagar ahora",
    "fecha": "hasta cuándo: «a más tardar el 5 de enero» o, si ya pasó, «lo antes posible»",
    "detalle": "la lista de cuotas que incluye",
}

PLANTILLA = """Hola {nombre}, te recuerdo el pago de la tarjeta: son {monto}. \
¿Me lo puedes pasar {fecha}? ¡Gracias!

{detalle}"""


@dataclass(frozen=True)
class Cobro:
    monto: Decimal
    limite: date | None  # None: todas las fechas límite ya pasaron
    cuotas: list


def validar_plantilla(texto):
    desconocidos = sorted(set(re.findall(r"\{(\w*)\}", texto)) - CAMPOS.keys())
    if desconocidos:
        raise ValidationError(
            "No conozco estos campos: " + ", ".join(f"{{{campo}}}" for campo in desconocidos)
        )


def calcular_cobro(cuotas, hoy):
    """Qué cobrar ahora: lo ya facturado o, si no hay nada, las cuotas del próximo pago."""
    pendientes = sorted(
        (cuota for cuota in cuotas if cuota.pendiente_persona),
        key=lambda c: (c.ciclo.pago, c.compra.descripcion, c.numero),
    )
    if not pendientes:
        return None
    cobrar = [cuota for cuota in pendientes if cuota.facturada] or [
        cuota for cuota in pendientes if cuota.ciclo.pago == pendientes[0].ciclo.pago
    ]
    return Cobro(
        monto=sum((cuota.pendiente_persona for cuota in cobrar), Decimal("0")),
        limite=min((c.ciclo.pago for c in cobrar if c.ciclo.pago >= hoy), default=None),
        cuotas=cobrar,
    )


def _dinero(monto):
    return f"${floatformat(monto, '2g')}"


def _plazo(limite, hoy):
    if limite is None:
        return "lo antes posible"
    if limite == hoy:
        return "hoy"
    return f"a más tardar el {formatear_fecha(limite, r'j \d\e F')}"


def _detalle(cuotas):
    lineas = [
        f"- {c.compra.descripcion}"
        + (f" (cuota {c.numero}/{c.compra.num_cuotas})" if c.compra.num_cuotas > 1 else "")
        + f": {_dinero(c.pendiente_persona)}"
        for c in cuotas
    ]
    if len(lineas) > MAXIMO_DETALLE:
        lineas = [*lineas[:MAXIMO_DETALLE], f"- y {len(lineas) - MAXIMO_DETALLE} cuotas más"]
    return "\n".join(lineas)


def redactar(plantilla, nombre, cobro, hoy):
    valores = {
        "nombre": nombre,
        "monto": _dinero(cobro.monto),
        "fecha": _plazo(cobro.limite, hoy),
        "detalle": _detalle(cobro.cuotas),
    }
    # De una sola pasada: un nombre que contenga «{monto}» no se vuelve a reemplazar.
    return re.sub(r"\{(\w+)\}", lambda m: valores.get(m[1], m[0]), plantilla).strip()


def enlace(whatsapp, texto):
    return f"https://wa.me/{whatsapp.removeprefix('+')}?text={quote(texto, safe='')}"
