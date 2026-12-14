import json
import os
import time
import random
from typing import List, Dict, Any
from scraper import nombre_tienda, obtener_datos_producto
from database import inicializar_db, insertar_precio, obtener_chollo_por_categoria, obtener_precios_anteriores
from analisis import evaluar, formatear_variacion
from ia_analyst import redactar_justificaciones
from notificador import enviar_alerta_discord

CATALOGO_PATH = os.getenv("CATALOGO_PATH", "catalogo.json")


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


def ejecutar_pipeline() -> None:
    """Orquesta el pipeline ETL: scraping de datos, persistencia SQL, inferencia por lotes con IA y alertas."""
    print("[INFO] Iniciando ejecución del pipeline ETL de monitoreo hardware...\n")
    catalogo = cargar_catalogo()

    # 1. Inicializacion y verificacion de la capa de persistencia
    print("[PASO 1] Verificando integridad de la base de datos...")
    inicializar_db()
    print("-" * 60)

    # 2. Extraccion de datos (Scraping)
    print(f"[PASO 2] Extrayendo información para {len(catalogo)} categorías de infraestructura...\n")

    for grupo in catalogo:
        spec = grupo["categoria_spec"]
        print(f"Procesando: {spec}")

        for url in grupo["urls"]:
            nombre_exacto, precio = obtener_datos_producto(url)

            # Persistencia en base de datos relacional
            if nombre_exacto and precio > 0:
                insertar_precio(spec, nombre_exacto, nombre_tienda(url), precio)
            else:
                print(f"[WARN] No se pudo extraer información válida de: {url}")

            # Estrategia anti-bot: retardo aleatorio (jitter) para emular comportamiento de navegación humana
            time.sleep(random.uniform(3.5, 7.2))

        print("-" * 60)

    # 3. Cálculo de variaciones y decisión de compra
    print("\n[PASO 3] Calculando variaciones respecto al historial...\n")

    evaluaciones = []
    mapa_productos = {}

    for grupo in catalogo:
        spec = grupo["categoria_spec"]
        mejor_opcion = obtener_chollo_por_categoria(spec)

        if not mejor_opcion:
            print(f"[INFO] Sin registros en las últimas 24h para: {spec}")
            continue

        mod_exacto, p_min, tienda, fecha = mejor_opcion
        evaluaciones.append(evaluar(spec, p_min, obtener_precios_anteriores(spec)))
        mapa_productos[spec] = {"modelo": mod_exacto, "url": grupo["urls"][0]}

    if not evaluaciones:
        print("[INFO] No hay datos suficientes para evaluar ninguna categoría.")
        return

    # 4. Justificaciones con el LLM y alertas
    justificaciones = redactar_justificaciones(evaluaciones)

    print("\n--- DECISIONES ---")
    for ev in evaluaciones:
        variacion = formatear_variacion(ev.variacion_pct)
        justificacion = justificaciones[ev.categoria]
        estado = "COMPRAR" if ev.comprar else "ESPERAR"

        print(f"Categoría: {ev.categoria}")
        print(f"Decisión:  {estado} (precio {ev.precio_hoy:.2f} EUR, variación {variacion})")
        print(f"Detalle:   {justificacion}\n")

        if ev.comprar:
            enviar_alerta_discord(
                categoria_spec=ev.categoria,
                producto_exacto=mapa_productos[ev.categoria]["modelo"],
                precio=ev.precio_hoy,
                variacion=variacion,
                resumen_ia=justificacion,
                url_producto=mapa_productos[ev.categoria]["url"],
            )

    print("\n[INFO] Ejecución del pipeline ETL finalizada con éxito.")


if __name__ == "__main__":
    ejecutar_pipeline()