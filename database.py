"""Persistencia del historial de precios en SQLite."""
import logging
import os
import sqlite3
from datetime import datetime
from typing import List, Optional, Tuple

DB_NAME = os.getenv("DB_PATH", "monitor_precios.db")

logger = logging.getLogger(__name__)


def inicializar_db() -> None:
    """
    Crea la tabla si no existe y un índice sobre (categoria_spec, fecha),
    que son los campos por los que filtran todas las consultas.
    """
    conexion = sqlite3.connect(DB_NAME)
    cursor = conexion.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS precios_hardware (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            categoria_spec TEXT NOT NULL,
            producto_exacto TEXT NOT NULL,
            tienda TEXT NOT NULL,
            precio REAL NOT NULL,
            fecha DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_spec_fecha
        ON precios_hardware (categoria_spec, fecha DESC);
    """)

    conexion.commit()
    conexion.close()
    logger.debug("Base de datos lista: %s", DB_NAME)


def insertar_precio(spec: str, producto: str, tienda: str, precio: float) -> None:
    """
    Guarda un precio con una consulta parametrizada.

    Args:
        spec: Categoría del producto.
        producto: Nombre exacto del modelo extraído.
        tienda: Dominio de la tienda.
        precio: Precio en euros.
    """
    try:
        conexion = sqlite3.connect(DB_NAME)
        cursor = conexion.cursor()
        cursor.execute("""
            INSERT INTO precios_hardware (categoria_spec, producto_exacto, tienda, precio, fecha)
            VALUES (?, ?, ?, ?, ?)
        """, (spec, producto, tienda, float(precio), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conexion.commit()
        conexion.close()
        logger.info("Guardado %s a %.2f EUR", spec, precio)
    except sqlite3.Error:
        logger.exception("No se pudo guardar el precio de %s", spec)


def obtener_chollo_por_categoria(spec: str, horas_ventana: int = 24) -> Optional[Tuple[str, float, str, str]]:
    """
    Devuelve el registro con el precio más bajo de las últimas `horas_ventana` horas.

    Returns:
        Tupla (producto_exacto, precio, tienda, fecha) o None si no hay registros.
    """
    conexion = sqlite3.connect(DB_NAME)
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT producto_exacto, precio, tienda, fecha
        FROM precios_hardware
        WHERE categoria_spec = ?
          AND datetime(fecha) >= datetime('now', '-' || ? || ' hours', 'localtime')
        ORDER BY precio ASC
        LIMIT 1
    """, (spec, str(horas_ventana)))
    resultado = cursor.fetchone()
    conexion.close()
    return resultado


def obtener_precios_anteriores(spec: str, horas_ventana: int = 24, limite: int = 10) -> List[float]:
    """
    Recupera los precios registrados antes de la ventana actual, del más reciente al más antiguo.
    Sirven como referencia para calcular la variación del precio de hoy.

    Args:
        spec: Categoría a consultar.
        horas_ventana: Los registros de las últimas `horas_ventana` horas no se incluyen.
        limite: Número máximo de precios a devolver.
    """
    conexion = sqlite3.connect(DB_NAME)
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT precio
        FROM precios_hardware
        WHERE categoria_spec = ?
          AND datetime(fecha) < datetime('now', '-' || ? || ' hours', 'localtime')
        ORDER BY fecha DESC
        LIMIT ?
    """, (spec, str(horas_ventana), limite))
    precios = [fila[0] for fila in cursor.fetchall()]
    conexion.close()
    return precios
