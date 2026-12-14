import time
import random
from typing import List, Dict, Any
from scraper import obtener_datos_pccomponentes
from database import inicializar_db, insertar_precio, obtener_chollo_por_categoria, obtener_precios_anteriores
from analisis import evaluar, formatear_variacion
from ia_analyst import redactar_justificaciones
from notificador import enviar_alerta_discord

# Catalogo Enterprise enfocado en servidores e infraestructura de Inteligencia Artificial
CATALOGO_IA: List[Dict[str, Any]] = [
    {
        "categoria_spec": "GPU Workstation Nvidia PNY L4 24GB Pasiva",
        "urls": [
            "https://www.pccomponentes.com/tarjeta-grafica-pny-l4-24gb-gddr6-enfriamiento-pasivo-para-estaciones-de-trabajo"
        ]
    },
    {
        "categoria_spec": "Procesador AMD EPYC 8324P 32 Núcleos 2,65 GHz Base 3 GHz Turbo Hexa-channel DDR5",
        "urls": [
            "https://www.pccomponentes.com/procesador-amd-epyc-8324p-32-nucleos-265-ghz-base-3-ghz-turbo-hexa-channel-ddr5"
        ]
    },
    {
        "categoria_spec": "SSD Enterprise Samsung PM9D3a 3.84TB PCIe 5.0",
        "urls": [
            "https://www.pccomponentes.com/disco-duro-samsung-pm9d3a-3-84tb-ssd-2-5-pcie-5-0-nvme-12000mb-s-enterprise"
        ]
    },
    {
        "categoria_spec": "RAM ECC Registered Kingston 32GB DDR5 4800MHz",
        "urls": [
            "https://www.pccomponentes.com/memoria-ram-kingston-ktd-pe548d8-32g-32gb-1x32gb-ddr5-4800mhz-cl40-ecc-registered"
        ]
    }
]


def ejecutar_pipeline() -> None:
    """Orquesta el pipeline ETL: scraping de datos, persistencia SQL, inferencia por lotes con IA y alertas."""
    print("[INFO] Iniciando ejecución del pipeline ETL de monitoreo hardware...\n")

    # 1. Inicializacion y verificacion de la capa de persistencia
    print("[PASO 1] Verificando integridad de la base de datos...")
    inicializar_db()
    print("-" * 60)

    # 2. Extraccion de datos (Scraping)
    print(f"[PASO 2] Extrayendo información para {len(CATALOGO_IA)} categorías de infraestructura...\n")

    for grupo in CATALOGO_IA:
        spec = grupo["categoria_spec"]
        print(f"Procesando: {spec}")

        for url in grupo["urls"]:
            nombre_exacto, precio = obtener_datos_pccomponentes(url)

            # Persistencia en base de datos relacional
            if nombre_exacto and precio > 0:
                insertar_precio(spec, nombre_exacto, "PcComponentes", precio)
            else:
                print(f"[WARN] No se pudo extraer información válida de: {url}")

            # Estrategia anti-bot: retardo aleatorio (jitter) para emular comportamiento de navegación humana
            time.sleep(random.uniform(3.5, 7.2))

        print("-" * 60)

    # 3. Cálculo de variaciones y decisión de compra
    print("\n[PASO 3] Calculando variaciones respecto al historial...\n")

    evaluaciones = []
    mapa_productos = {}

    for grupo in CATALOGO_IA:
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