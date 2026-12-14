import pytest

from analisis import calcular_variacion, decidir_compra, evaluar, formatear_variacion


def test_variacion_respecto_a_la_mediana():
    assert calcular_variacion(900, [1000, 1010, 990]) == -10.0


def test_mediana_ignora_un_precio_anomalo():
    # Un precio mal extraído (10 EUR) no cambia la referencia
    assert calcular_variacion(950, [1000, 10, 1000]) == -5.0


def test_sin_historial_no_hay_variacion():
    assert calcular_variacion(900, []) is None


@pytest.mark.parametrize("variacion, umbral, esperado", [
    (-10.0, 5, True),
    (-5.0, 5, True),
    (-4.99, 5, False),
    (3.0, 5, False),
    (None, 5, False),
])
def test_decidir_compra(variacion, umbral, esperado):
    assert decidir_compra(variacion, umbral) is esperado


def test_evaluar_sin_historial_espera():
    ev = evaluar("GPU", 900, [])
    assert ev.precio_referencia is None
    assert ev.comprar is False


def test_formatear_variacion():
    assert formatear_variacion(-7.5) == "-7.50%"
    assert formatear_variacion(2) == "+2.00%"
    assert formatear_variacion(None) == "N/D"
