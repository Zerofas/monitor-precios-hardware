import json

import pytest

from scraper import extraer_de_html, nombre_tienda, parsear_precio


@pytest.mark.parametrize("texto, esperado", [
    ("1.234,56 €", 1234.56),
    ("1,234.56", 1234.56),
    ("899,90", 899.90),
    ("1234.5", 1234.5),
    ("1.234", 1234.0),
    ("12.345.678,90", 12345678.90),
    (1599, 1599.0),
    ("Precio: 2.499,00 EUR", 2499.0),
])
def test_parsear_precio(texto, esperado):
    assert parsear_precio(texto) == pytest.approx(esperado)


@pytest.mark.parametrize("texto", ["", "sin precio", None])
def test_parsear_precio_invalido(texto):
    assert parsear_precio(texto) is None


def _jsonld(datos):
    return f'<script type="application/ld+json">{json.dumps(datos)}</script>'


def test_jsonld_dentro_de_graph():
    html = _jsonld({"@graph": [
        {"@type": "WebPage", "name": "Página"},
        {"@type": "Product", "name": "GPU L4", "offers": {"price": "2.499,90"}},
    ]})
    assert extraer_de_html(html) == ("GPU L4", 2499.90)


def test_jsonld_con_ofertas_anidadas():
    html = _jsonld({"@type": "Product", "name": "SSD",
                    "offers": [{"@type": "AggregateOffer", "offers": [{"price": 810.5}]}]})
    assert extraer_de_html(html) == ("SSD", 810.5)


def test_jsonld_corrupto_pasa_a_etiquetas_meta():
    html = ('<script type="application/ld+json">{no es json</script>'
            '<meta property="og:title" content="RAM ECC">'
            '<meta property="product:price:amount" content="1.049,00">')
    assert extraer_de_html(html) == ("RAM ECC", 1049.0)


def test_fallback_por_selector_css():
    html = '<h1>Procesador EPYC</h1><div class="price">1.899,99 €</div>'
    assert extraer_de_html(html) == ("Procesador EPYC", 1899.99)


def test_fallback_por_texto():
    html = "<h1>Disco</h1><p>Ahora solo 349,00 € con envío gratis</p>"
    assert extraer_de_html(html) == ("Disco", 349.0)


def test_sin_precio_devuelve_none():
    assert extraer_de_html("<h1>Producto</h1><p>Agotado</p>") == (None, 0.0)


def test_nombre_tienda():
    assert nombre_tienda("https://www.pccomponentes.com/producto") == "pccomponentes.com"
    assert nombre_tienda("no es una url") == "desconocida"
