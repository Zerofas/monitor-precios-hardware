"""Cálculo determinista de la variación de precio y de la decisión de compra."""
import os
import statistics
from dataclasses import dataclass
from typing import List, Optional

# Bajada mínima (en %) respecto al precio de referencia para recomendar la compra
UMBRAL_COMPRA_PCT = float(os.getenv("UMBRAL_COMPRA_PCT", "5"))


@dataclass
class Evaluacion:
    categoria: str
    precio_hoy: float
    precio_referencia: Optional[float]
    variacion_pct: Optional[float]
    comprar: bool


def calcular_variacion(precio_hoy: float, precios_anteriores: List[float]) -> Optional[float]:
    """
    Variación porcentual del precio actual respecto a la mediana de los precios anteriores.
    Se usa la mediana para que un precio mal extraído no distorsione la referencia.

    Returns:
        La variación redondeada a 2 decimales (negativa = bajada), o None sin historial.
    """
    if not precios_anteriores:
        return None
    referencia = statistics.median(precios_anteriores)
    if referencia <= 0:
        return None
    return round((precio_hoy - referencia) / referencia * 100, 2)


def decidir_compra(variacion_pct: Optional[float], umbral_pct: float = UMBRAL_COMPRA_PCT) -> bool:
    """Recomienda comprar solo si el precio ha bajado al menos `umbral_pct` %."""
    return variacion_pct is not None and variacion_pct <= -umbral_pct


def evaluar(categoria: str, precio_hoy: float, precios_anteriores: List[float],
            umbral_pct: float = UMBRAL_COMPRA_PCT) -> Evaluacion:
    """Agrupa el cálculo de referencia, variación y decisión para una categoría."""
    variacion = calcular_variacion(precio_hoy, precios_anteriores)
    referencia = statistics.median(precios_anteriores) if precios_anteriores else None
    return Evaluacion(
        categoria=categoria,
        precio_hoy=precio_hoy,
        precio_referencia=referencia,
        variacion_pct=variacion,
        comprar=decidir_compra(variacion, umbral_pct),
    )


def formatear_variacion(variacion_pct: Optional[float]) -> str:
    """Devuelve la variación como texto con signo, p. ej. "-7.50%", o "N/D"."""
    return "N/D" if variacion_pct is None else f"{variacion_pct:+.2f}%"
