from decimal import Decimal

CENTAVO = Decimal("0.01")


def repartir(monto, partes):
    """Divide un monto sin perder centavos; los que sobran van a las primeras cuotas."""
    centavos, sobrantes = divmod(int(monto / CENTAVO), partes)
    return [CENTAVO * (centavos + (n < sobrantes)) for n in range(partes)]
