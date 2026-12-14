from datetime import datetime
from unittest.mock import patch

import requests

import notificador

ARGS = dict(categoria_spec="GPU", producto_exacto="PNY L4", precio=2299.0,
            variacion="-8.00%", resumen_ia="Baja un 8 %.", url_producto="https://tienda/gpu")


def test_payload_con_timestamp_iso():
    embed = notificador.construir_payload(**ARGS)["embeds"][0]
    assert datetime.fromisoformat(embed["timestamp"]).tzinfo is not None
    assert embed["color"] == notificador.COLOR_BAJADA


def test_sin_webhook_no_envia(monkeypatch):
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    with patch("notificador.requests.post") as post:
        assert notificador.enviar_alerta_discord(**ARGS) is False
        post.assert_not_called()


def test_envio_correcto(monkeypatch):
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.test/webhook")
    with patch("notificador.requests.post") as post:
        post.return_value.status_code = 204
        assert notificador.enviar_alerta_discord(**ARGS) is True


def test_error_de_red_no_lanza_excepcion(monkeypatch):
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.test/webhook")
    with patch("notificador.requests.post", side_effect=requests.exceptions.ConnectionError):
        assert notificador.enviar_alerta_discord(**ARGS) is False
