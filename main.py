"""Punto de entrada: ejecuta una pasada completa del pipeline (extracción, guardado, análisis y alertas)."""
import json
import logging
import os
import random
import time
from typing import Any, Dict, List

from analisis import evaluar, formatear_variacion
from database import inicializar_db, insertar_precio, obtener_chollo_por_categoria, obtener_precios_anteriores
from ia_analyst import redactar_justificaciones
from notificador import enviar_alerta_discord
from scraper import nombre_tienda, obtener_datos_producto

CATALOGO_PATH = os.getenv("CATALOGO_PATH", "catalogo.json")

logger = logging.getLogger(__name__)


def configurar_logging() -> None:
    """Configura el formato de los logs. El nivel se puede cambiar con LOG_LEVEL (por defecto INFO)."""
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def cargar_catalogo(ruta: str = CATALOGO_PATH) -> List[Dict[str, Any]]:
    """
    Lee la lista de categorías a vigilar desde un archivo JSON.
    Cada entrada tiene "categoria_spec" (nombre de la categoría) y "urls" (páginas de producto).
    """
    with open(ruta, encoding="utf-8") as f:
        catalogo = json.load(f)
    for grupo in catalogo:
        if not grupo.get("categoria_spec") or not grupo.get("urls"):
            raise ValueError(f"Entrada de catálogo incompleta: {grupo}")
    return catalogo


def extraer_y_guardar(catalogo: List[Dict[str, Any]]) -> None:
    """Fase 1: descarga el precio de cada URL del catálogo y lo guarda en la base de datos."""
    for grupo in catalogo:
        spec = grupo["categoria_spec"]
        logger.info("Procesando: %s", spec)

        for url in grupo["urls"]:
            nombre_exacto, precio = obtener_datos_producto(url)
            if nombre_exacto and precio > 0:
                insertar_precio(spec, nombre_exacto, nombre_tienda(url), precio)
            else:
                logger.warning("No se pudo extraer el precio de %s", url)

            # Pausa aleatoria entre peticiones para no saturar la tienda
            time.sleep(random.uniform(3.5, 7.2))


def evaluar_y_notificar(catalogo: List[Dict[str, Any]]) -> None:
    """Fase 2: compara el precio de hoy con el historial, explica la decisión y envía las alertas."""
    evaluaciones = []
    urls = {}

    for grupo in catalogo:
        spec = grupo["categoria_spec"]
        mejor_opcion = obtener_chollo_por_categoria(spec)
        if not mejor_opcion:
            logger.info("Sin registros en las últimas 24 h para: %s", spec)
            continue

        modelo, precio_min, _tienda, _fecha = mejor_opcion
        evaluaciones.append(evaluar(spec, precio_min, obtener_precios_anteriores(spec)))
        urls[spec] = (modelo, grupo["urls"][0])

    if not evaluaciones:
        logger.info("No hay datos suficientes para evaluar ninguna categoría.")
        return

    justificaciones = redactar_justificaciones(evaluaciones)

    for ev in evaluaciones:
        variacion = formatear_variacion(ev.variacion_pct)
        justificacion = justificaciones[ev.categoria]
        logger.info("%s | %s | %.2f EUR (%s) | %s", "COMPRAR" if ev.comprar else "ESPERAR",
                    ev.categoria, ev.precio_hoy, variacion, justificacion)

        if ev.comprar:
            modelo, url = urls[ev.categoria]
            enviar_alerta_discord(
                categoria_spec=ev.categoria,
                producto_exacto=modelo,
                precio=ev.precio_hoy,
                variacion=variacion,
                resumen_ia=justificacion,
                url_producto=url,
            )


def ejecutar_pipeline() -> None:
    """Ejecuta una pasada completa del pipeline."""
    catalogo = cargar_catalogo()
    logger.info("Inicio del pipeline: %d categorías en el catálogo", len(catalogo))

    inicializar_db()
    extraer_y_guardar(catalogo)
    evaluar_y_notificar(catalogo)

    logger.info("Pipeline finalizado")


if __name__ == "__main__":
    configurar_logging()
    ejecutar_pipeline()
