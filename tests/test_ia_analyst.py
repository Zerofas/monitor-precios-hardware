import json
from unittest.mock import MagicMock, patch

from analisis import evaluar
from ia_analyst import justificacion_por_defecto, redactar_justificaciones

EVALUACIONES = [evaluar("GPU", 900, [1000]), evaluar("RAM", 300, [])]


def _cliente_que_responde(contenido):
    cliente = MagicMock()
    mensaje = MagicMock(content=contenido)
    cliente.chat.completions.create.return_value.choices = [MagicMock(message=mensaje)]
    return cliente


def test_sin_api_key_usa_texto_por_defecto(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    resultado = redactar_justificaciones(EVALUACIONES)
    assert resultado == {ev.categoria: justificacion_por_defecto(ev) for ev in EVALUACIONES}


def test_usa_el_texto_del_modelo_y_completa_lo_que_falta():
    respuesta = json.dumps({"justificaciones": [{"categoria": "GPU", "texto": "Baja un 10 %."}]})
    resultado = redactar_justificaciones(EVALUACIONES, cliente=_cliente_que_responde(respuesta))
    assert resultado["GPU"] == "Baja un 10 %."
    assert "historial" in resultado["RAM"]


def test_ignora_categorias_inventadas_por_el_modelo():
    respuesta = json.dumps({"justificaciones": [{"categoria": "CPU", "texto": "Inventado"}]})
    resultado = redactar_justificaciones(EVALUACIONES, cliente=_cliente_que_responde(respuesta))
    assert "CPU" not in resultado


def test_json_invalido_reintenta_y_usa_texto_por_defecto():
    cliente = _cliente_que_responde("esto no es json")
    with patch("ia_analyst.time.sleep"):
        resultado = redactar_justificaciones(EVALUACIONES, max_reintentos=2, cliente=cliente)
    assert cliente.chat.completions.create.call_count == 2
    assert resultado["GPU"] == justificacion_por_defecto(EVALUACIONES[0])
