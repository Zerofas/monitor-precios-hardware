import json

import pytest

from main import cargar_catalogo


def test_el_catalogo_del_repositorio_es_valido():
    catalogo = cargar_catalogo("catalogo.json")
    assert catalogo and all(g["urls"] for g in catalogo)


def test_catalogo_incompleto_da_error(tmp_path):
    ruta = tmp_path / "catalogo.json"
    ruta.write_text(json.dumps([{"categoria_spec": "GPU", "urls": []}]), encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_catalogo(str(ruta))
