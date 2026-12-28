from datetime import date, timedelta

import pytest

from tarjetas.ciclos import calcular_ciclo, fecha_en_mes, sumar_meses


@pytest.mark.parametrize(
    ("periodo", "meses", "esperado"),
    [
        (date(2026, 12, 1), 1, date(2027, 1, 1)),
        (date(2027, 1, 1), -1, date(2026, 12, 1)),
        (date(2026, 5, 31), 1, date(2026, 6, 1)),
        (date(2026, 5, 1), -12, date(2025, 5, 1)),
    ],
)
def test_sumar_meses(periodo, meses, esperado):
    assert sumar_meses(periodo, meses) == esperado


@pytest.mark.parametrize(
    ("anio", "mes", "dia", "esperado"),
    [(2027, 2, 31, 28), (2028, 2, 31, 29), (2027, 4, 31, 30), (2027, 1, 31, 31), (2027, 2, 5, 5)],
)
def test_dias_que_no_existen_en_el_mes(anio, mes, dia, esperado):
    assert fecha_en_mes(date(anio, mes, 1), dia) == date(anio, mes, esperado)


@pytest.mark.parametrize(
    ("periodo", "dia_corte", "dia_pago", "corte", "pago"),
    [
        # Pago el mismo mes, el mes siguiente y al cambiar de año.
        (date(2027, 3, 1), 5, 20, date(2027, 3, 5), date(2027, 3, 20)),
        (date(2027, 3, 1), 20, 5, date(2027, 3, 20), date(2027, 4, 5)),
        (date(2026, 12, 1), 20, 5, date(2026, 12, 20), date(2027, 1, 5)),
        # Meses cortos.
        (date(2027, 1, 1), 31, 30, date(2027, 1, 31), date(2027, 2, 28)),
        (date(2027, 2, 1), 31, 15, date(2027, 2, 28), date(2027, 3, 15)),
        (date(2027, 2, 1), 10, 30, date(2027, 2, 10), date(2027, 2, 28)),
        # Mismo día: el pago pasa al mes siguiente.
        (date(2027, 3, 1), 15, 15, date(2027, 3, 15), date(2027, 4, 15)),
        (date(2027, 2, 1), 30, 31, date(2027, 2, 28), date(2027, 3, 31)),
    ],
)
def test_calcular_ciclo(periodo, dia_corte, dia_pago, corte, pago):
    ciclo = calcular_ciclo(periodo, dia_corte, dia_pago)
    assert (ciclo.corte, ciclo.pago) == (corte, pago)


def test_todas_las_combinaciones_de_dias_son_coherentes():
    """El pago siempre va después del corte, y los cortes siempre avanzan."""
    for dia_corte in range(1, 32):
        for dia_pago in range(1, 32):
            anterior = None
            for meses in range(26):  # incluye febrero normal y bisiesto
                ciclo = calcular_ciclo(sumar_meses(date(2027, 1, 1), meses), dia_corte, dia_pago)
                assert timedelta(0) < ciclo.pago - ciclo.corte <= timedelta(days=60)
                assert anterior is None or ciclo.corte > anterior
                anterior = ciclo.corte
