"""
Redacción de las justificaciones con un LLM (Groq, Llama 3.3 70B).

El modelo no decide nada: recibe la decisión y los números ya calculados en
analisis.py y solo los explica en lenguaje natural. Si la API no está
configurada o falla, se usa un texto generado a partir de los mismos datos.
"""
import json
import logging
import os
import time
from dataclasses import asdict
from typing import Dict, List, Optional

from dotenv import load_dotenv
from groq import Groq

from analisis import Evaluacion, formatear_variacion

load_dotenv()

logger = logging.getLogger(__name__)

MODELO = "llama-3.3-70b-versatile"

PROMPT_SISTEMA = """
Eres un asistente que explica decisiones de compra de hardware ya tomadas.

Reglas:
1. No cambies la decisión ni los números: ya están calculados.
2. Escribe una o dos frases por categoría, en español, citando el precio actual,
   el precio de referencia y la variación.
3. Si no hay precio de referencia, explica que aún no hay historial suficiente.

Devuelve solo un objeto JSON con esta estructura:
{"justificaciones": [{"categoria": "nombre de la categoría", "texto": "explicación"}]}
"""


def _crear_cliente() -> Optional[Groq]:
    api_key = os.getenv("GROQ_API_KEY")
    return Groq(api_key=api_key) if api_key else None


def justificacion_por_defecto(ev: Evaluacion) -> str:
    """Texto de respaldo construido sin LLM a partir de la evaluación."""
    if ev.precio_referencia is None:
        return "Sin historial suficiente para comparar; se mantiene a la espera."
    accion = "Se recomienda comprar" if ev.comprar else "Se mantiene a la espera"
    return (f"{accion}: {ev.precio_hoy:.2f} EUR frente a una referencia de "
            f"{ev.precio_referencia:.2f} EUR ({formatear_variacion(ev.variacion_pct)}).")


def redactar_justificaciones(evaluaciones: List[Evaluacion], max_reintentos: int = 3,
                             cliente: Optional[Groq] = None) -> Dict[str, str]:
    """
    Pide al LLM una justificación por categoría en una sola llamada para todo el lote.

    Returns:
        Diccionario {categoria: justificación}. Siempre incluye todas las categorías:
        las que el modelo no devuelva usan justificacion_por_defecto().
    """
    resultado = {ev.categoria: justificacion_por_defecto(ev) for ev in evaluaciones}
    if not evaluaciones:
        return resultado

    cliente = cliente or _crear_cliente()
    if cliente is None:
        logger.warning("GROQ_API_KEY no configurada; se usan justificaciones sin LLM")
        return resultado

    datos = [asdict(ev) for ev in evaluaciones]
    prompt_usuario = f"Explica estas decisiones:\n{json.dumps(datos, indent=2, ensure_ascii=False)}"

    for intento in range(1, max_reintentos + 1):
        try:
            logger.info("Solicitando justificaciones a Groq (intento %d)", intento)
            respuesta = cliente.chat.completions.create(
                model=MODELO,
                messages=[
                    {"role": "system", "content": PROMPT_SISTEMA},
                    {"role": "user", "content": prompt_usuario},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
            )
            contenido = json.loads(respuesta.choices[0].message.content)
            for item in contenido.get("justificaciones", []):
                categoria, texto = item.get("categoria"), item.get("texto")
                if categoria in resultado and texto:
                    resultado[categoria] = texto
            return resultado

        except Exception as e:
            logger.warning("Error al llamar a Groq: %s", e)
            if intento < max_reintentos:
                time.sleep(5 * intento)

    logger.error("Groq no respondió; se usan justificaciones sin LLM")
    return resultado
