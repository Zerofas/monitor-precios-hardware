"""
Extracción del nombre y el precio de una página de producto.

Prueba tres métodos en orden y se queda con el primero que funciona:
1. Datos estructurados JSON-LD (schema.org/Product).
2. Etiquetas meta (OpenGraph / Twitter).
3. Selectores CSS y expresiones regulares sobre el HTML.
"""
import json
import logging
import re
from typing import Any, Optional, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

SIN_RESULTADO: Tuple[Optional[str], float] = (None, 0.0)

# El cliente se identifica como lo que es: no se hace pasar por un navegador
# ni intenta saltarse las protecciones anti-bot de las tiendas.
CABECERAS = {
    "User-Agent": "monitor-precios-hardware/1.0 "
                  "(proyecto educativo; +https://github.com/Zerofas/monitor-precios-hardware)"
}


def parsear_precio(texto: Any) -> Optional[float]:
    """
    Convierte un precio en texto a float, tanto en formato europeo como anglosajón.

    Ejemplos: "1.234,56 €" -> 1234.56 | "1,234.56" -> 1234.56 | "899,90" -> 899.9
    | "1234.5" -> 1234.5 | "1.234" -> 1234.0

    Returns:
        El precio como float, o None si el texto no contiene un número válido.
    """
    limpio = re.sub(r"[^\d,.]", "", str(texto))
    if not limpio:
        return None

    if "," in limpio and "." in limpio:
        # El separador que aparece último es el decimal
        if limpio.rfind(",") > limpio.rfind("."):
            limpio = limpio.replace(".", "").replace(",", ".")
        else:
            limpio = limpio.replace(",", "")
    elif "," in limpio:
        # Solo comas: decimal si le siguen 1-2 dígitos, si no son miles
        enteros, _, decimales = limpio.rpartition(",")
        if len(decimales) in (1, 2) and limpio.count(",") == 1:
            limpio = f"{enteros}.{decimales}"
        else:
            limpio = limpio.replace(",", "")
    elif limpio.count(".") > 1 or re.fullmatch(r"\d{1,3}\.\d{3}", limpio):
        # Solo puntos: "1.234.567" o "1.234" se leen como miles
        limpio = limpio.replace(".", "")

    try:
        return float(limpio)
    except ValueError:
        return None


# Precio con miles opcionales y dos decimales: "1.234,56", "1,234.56", "899,90"
PATRON_PRECIO = r"(\d{1,3}(?:[.,\s]\d{3})*[.,]\d{2})"


def buscar_producto_recursivo(obj: Any) -> Optional[Tuple[str, Any]]:
    """
    Recorre un JSON-LD (diccionarios, listas o bloques @graph) y devuelve el nombre
    y el precio del primer nodo de tipo producto que tenga ambos.
    """
    if isinstance(obj, dict):
        tipo = str(obj.get("@type", "")).lower()
        if any(k in tipo for k in ("product", "itempage", "individualproduct")):
            nombre = obj.get("name")
            precio = _buscar_precio(obj)
            if nombre and precio:
                return nombre, precio

        for valor in obj.values():
            res = buscar_producto_recursivo(valor)
            if res:
                return res

    elif isinstance(obj, list):
        for elemento in obj:
            res = buscar_producto_recursivo(elemento)
            if res:
                return res

    return None


def _buscar_precio(nodo: dict) -> Any:
    """Busca el precio en el propio nodo, en "offers" (también anidadas) o en "priceSpecification"."""
    for fuente in (nodo, nodo.get("offers", {}), nodo.get("priceSpecification", {})):
        for item in fuente if isinstance(fuente, list) else [fuente]:
            if not isinstance(item, dict):
                continue
            precio = item.get("price") or item.get("lowPrice") or item.get("highPrice")
            if not precio and "offers" in item:
                subofertas = item["offers"] if isinstance(item["offers"], list) else [item["offers"]]
                precio = next((o.get("price") or o.get("lowPrice")
                               for o in subofertas if isinstance(o, dict)
                               and (o.get("price") or o.get("lowPrice"))), None)
            if precio:
                return precio
    return None


def nombre_tienda(url: str) -> str:
    """Devuelve el dominio de la tienda a partir de la URL, p. ej. "pccomponentes.com"."""
    dominio = urlparse(url).netloc.lower()
    return dominio.removeprefix("www.") or "desconocida"


def extraer_de_html(html: str) -> Tuple[Optional[str], float]:
    """
    Extrae (nombre, precio) del HTML de una página de producto.

    Returns:
        (nombre, precio), o (None, 0.0) si ninguno de los tres métodos funciona.
    """
    soup = BeautifulSoup(html, "html.parser")

    # 1. JSON-LD
    for script in soup.find_all("script", type="application/ld+json"):
        contenido = script.text.strip() if script.text else ""
        if not contenido:
            continue
        try:
            resultado = buscar_producto_recursivo(json.loads(contenido))
        except json.JSONDecodeError:
            continue
        if resultado:
            precio = parsear_precio(resultado[1])
            if precio:
                logger.debug("Precio obtenido por JSON-LD")
                return str(resultado[0]).strip(), precio

    # 2. Etiquetas meta
    nombre_meta = soup.find("meta", property="og:title") or soup.find("meta", attrs={"name": "twitter:title"})
    precio_meta = soup.find("meta", property="product:price:amount") or soup.find("meta", property="og:price:amount")
    if nombre_meta and precio_meta:
        nombre = nombre_meta.get("content", "").strip()
        precio = parsear_precio(precio_meta.get("content", ""))
        if nombre and precio:
            logger.debug("Precio obtenido por etiquetas meta")
            return nombre, precio

    # 3. Selectores CSS y expresiones regulares
    logger.debug("Sin datos estructurados; se busca el precio en el HTML")
    h1 = soup.find("h1")
    nombre = h1.text.strip() if h1 else "Modelo desconocido"

    selector = soup.select_one('#precio-main, .price, [data-price], [class*="price"], [class*="Precio"]')
    match = re.search(PATRON_PRECIO, selector.text) if selector else None
    if not match:
        match = re.search(PATRON_PRECIO + r"\s*(?:€|EUR|euros)", soup.text, re.IGNORECASE)
    if match:
        precio = parsear_precio(match.group(1))
        if precio:
            return nombre, precio

    return SIN_RESULTADO


def obtener_datos_producto(url: str) -> Tuple[Optional[str], float]:
    """
    Descarga la página con requests y extrae el nombre y el precio.
    Si la tienda bloquea las peticiones automatizadas, se registra el error y no se reintenta.

    Returns:
        (nombre, precio), o (None, 0.0) si la descarga o la extracción fallan.
    """
    try:
        response = requests.get(url, headers=CABECERAS, timeout=15)
    except requests.RequestException as e:
        logger.error("Error al descargar %s: %s", url, e)
        return SIN_RESULTADO

    if response.status_code != 200:
        logger.error("HTTP %s al descargar %s", response.status_code, url)
        return SIN_RESULTADO

    # Se fuerza UTF-8 para evitar caracteres mal decodificados (p. ej. "GrÃ¡fica")
    response.encoding = "utf-8"
    nombre, precio = extraer_de_html(response.text)

    if nombre:
        logger.info("Extraído: %s -> %.2f EUR", nombre[:50], precio)
    else:
        logger.warning("No se encontró el precio en %s", url)
    return nombre, precio
