"""Envío de alertas a Discord mediante webhook."""
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

COLOR_BAJADA = 0x2B8A3E
COLOR_AVISO = 0x1971C2


def construir_payload(categoria_spec: str, producto_exacto: str, precio: float,
                      variacion: str, resumen_ia: str, url_producto: str) -> Dict[str, Any]:
    """Construye el mensaje con el formato de embeds de Discord."""
    return {
        "username": "Monitor de precios de hardware",
        "embeds": [
            {
                "title": f"Bajada de precio: {categoria_spec}",
                "url": url_producto,
                "color": COLOR_BAJADA if variacion.startswith("-") else COLOR_AVISO,
                "fields": [
                    {"name": "Modelo", "value": f"`{producto_exacto}`", "inline": False},
                    {"name": "Precio actual", "value": f"**{precio:.2f} EUR**", "inline": True},
                    {"name": "Variación", "value": f"**{variacion}**", "inline": True},
                    {"name": "Explicación", "value": resumen_ia, "inline": False},
                ],
                "footer": {"text": "monitor-precios-hardware"},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }


def enviar_alerta_discord(categoria_spec: str, producto_exacto: str, precio: float,
                          variacion: str, resumen_ia: str, url_producto: str) -> bool:
    """
    Envía la alerta al webhook definido en DISCORD_WEBHOOK_URL.
    Un fallo aquí se registra pero no detiene el pipeline.

    Returns:
        True si Discord aceptó el mensaje, False en cualquier otro caso.
    """
    webhook_url: Optional[str] = os.getenv("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        logger.warning("DISCORD_WEBHOOK_URL no definida; no se envía la alerta de %s", categoria_spec)
        return False

    payload = construir_payload(categoria_spec, producto_exacto, precio, variacion, resumen_ia, url_producto)

    try:
        response = requests.post(webhook_url, json=payload, timeout=10)
    except requests.exceptions.RequestException as e:
        logger.error("Error de red al enviar la alerta a Discord: %s", e)
        return False

    if response.status_code in (200, 204):
        logger.info("Alerta enviada a Discord: %s", categoria_spec)
        return True

    logger.error("Discord rechazó la alerta (HTTP %s)", response.status_code)
    return False
