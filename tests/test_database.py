import sqlite3

import pytest

import database


@pytest.fixture
def db(tmp_path, monkeypatch):
    ruta = str(tmp_path / "test.db")
    monkeypatch.setattr(database, "DB_NAME", ruta)
    database.inicializar_db()
    return ruta


def _insertar_antiguo(ruta, spec, precio, dias):
    con = sqlite3.connect(ruta)
    con.execute(
        "INSERT INTO precios_hardware (categoria_spec, producto_exacto, tienda, precio, fecha) "
        "VALUES (?, 'Modelo', 'tienda', ?, datetime('now', ?, 'localtime'))",
        (spec, precio, f"-{dias} days"),
    )
    con.commit()
    con.close()


def test_chollo_devuelve_el_minimo_de_las_ultimas_24h(db):
    database.insertar_precio("GPU", "Modelo A", "tienda", 1100)
    database.insertar_precio("GPU", "Modelo B", "tienda", 1050)
    _insertar_antiguo(db, "GPU", 900, dias=3)  # fuera de la ventana

    producto, precio, _, _ = database.obtener_chollo_por_categoria("GPU")
    assert (producto, precio) == ("Modelo B", 1050)


def test_chollo_sin_registros(db):
    assert database.obtener_chollo_por_categoria("No existe") is None


def test_precios_anteriores_excluye_la_ventana_actual(db):
    database.insertar_precio("GPU", "Modelo", "tienda", 1000)
    _insertar_antiguo(db, "GPU", 1200, dias=5)
    _insertar_antiguo(db, "GPU", 1100, dias=2)
    _insertar_antiguo(db, "RAM", 300, dias=2)

    assert database.obtener_precios_anteriores("GPU") == [1100, 1200]


def test_precios_anteriores_respeta_el_limite(db):
    for dias in range(2, 8):
        _insertar_antiguo(db, "GPU", 1000 + dias, dias=dias)
    assert len(database.obtener_precios_anteriores("GPU", limite=3)) == 3
