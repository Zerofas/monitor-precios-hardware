# Monitor de precios de hardware

[![CI](https://github.com/Zerofas/monitor-precios-hardware/actions/workflows/ci.yml/badge.svg)](https://github.com/Zerofas/monitor-precios-hardware/actions/workflows/ci.yml)

![Arquitectura del pipeline](docs/arquitectura.svg)

Pipeline ETL en Python que vigila el precio de componentes de hardware para IA (GPU, CPU de servidor, SSD y RAM ECC), guarda el historial en SQLite y avisa por Discord cuando un precio baja de forma significativa.

Cada ejecución:

1. **Extrae** el nombre y el precio de cada producto del catálogo.
2. **Guarda** el precio en SQLite.
3. **Compara** el precio de hoy con la mediana de los precios anteriores y decide si es buen momento para comprar.
4. **Explica** cada decisión con un LLM (Llama 3.3 70B a través de Groq).
5. **Avisa** por Discord de las bajadas.

Es un proyecto personal para practicar scraping, persistencia, integración con APIs, tests y despliegue, no una herramienta pensada para un uso real. Por eso algunas partes priorizan el aprendizaje sobre la eficiencia:

- **El LLM no es necesario.** Solo redacta una explicación que el texto de respaldo ya da. Está para practicar la integración con una API de IA.
- **El scraping es deliberadamente simple.** Usa `requests`, se identifica en el User-Agent y no intenta saltarse las protecciones anti-bot, así que algunas tiendas pueden bloquearlo. En un entorno real, los precios se obtendrían de la API de un distribuidor.

Lo he desarrollado con asistencia de IA; el diseño, las decisiones técnicas y la revisión del código son míos.

## Decisiones de diseño

**El LLM no decide, solo explica.** La variación y la decisión de compra se calculan en Python (`analisis.py`): es una operación aritmética, y así el resultado es exacto, reproducible y fácil de probar. El LLM recibe esos datos ya calculados y redacta una explicación breve. Si la API falla o no hay clave configurada, el pipeline sigue funcionando con una explicación generada a partir de los mismos datos.

**La referencia es la mediana.** El precio de hoy se compara con la mediana de los últimos registros (anteriores a las últimas 24 h). Si un día el scraper extrae un precio erróneo, la mediana apenas se mueve; la media sí.

**Extracción con tres métodos.** `scraper.py` intenta, por orden, los datos estructurados JSON-LD (schema.org), las etiquetas meta de OpenGraph y, como último recurso, selectores CSS y expresiones regulares. Los precios se convierten con una única función que entiende formatos como `1.234,56` y `1,234.56`.

**Una sola llamada al LLM por ejecución.** Todas las categorías se envían juntas en modo JSON, con reintentos si la API no responde.

**Fallos aislados.** Un producto que no se puede extraer o una alerta que no se puede enviar se registran en el log, pero no detienen el resto del pipeline.

## Estructura

| Archivo | Responsabilidad |
| --- | --- |
| `main.py` | Orquesta las fases y configura el logging. |
| `scraper.py` | Descarga la página con `requests` y extrae nombre y precio. |
| `database.py` | Esquema SQLite, inserción con consultas parametrizadas y consultas del historial. |
| `analisis.py` | Variación respecto a la mediana y decisión de compra. |
| `ia_analyst.py` | Explicaciones con Groq y texto de respaldo. |
| `notificador.py` | Alertas por webhook de Discord. |
| `catalogo.json` | Categorías y URLs a vigilar. |
| `tests/` | Tests unitarios con pytest (sin acceso a red). |

## Instalación

Requiere Python 3.10 o superior.

```bash
git clone https://github.com/Zerofas/monitor-precios-hardware.git
cd monitor-precios-hardware

python3 -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env
```

### Variables de entorno

| Variable | Por defecto | Descripción |
| --- | --- | --- |
| `GROQ_API_KEY` | — | Clave de [Groq](https://console.groq.com/). Sin ella, las explicaciones se generan sin LLM. |
| `DISCORD_WEBHOOK_URL` | — | Webhook de Discord. Sin él, las alertas solo aparecen en el log. |
| `UMBRAL_COMPRA_PCT` | `5` | Bajada mínima, en %, para recomendar la compra. |
| `LOG_LEVEL` | `INFO` | Nivel de detalle del log. |
| `DB_PATH` | `monitor_precios.db` | Ruta de la base de datos SQLite. |
| `CATALOGO_PATH` | `catalogo.json` | Ruta del catálogo. |

### Catálogo

Para vigilar otros productos basta con editar `catalogo.json`:

```json
[
  {
    "categoria_spec": "GPU Nvidia PNY L4 24GB",
    "urls": ["https://www.pccomponentes.com/..."]
  }
]
```

## Uso

```bash
python main.py
```

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Los tests se ejecutan en GitHub Actions en cada push, junto con la construcción de la imagen Docker.

### Docker

```bash
docker build -t monitor-precios-hardware .
docker run --rm --env-file .env -v precios-data:/app/data monitor-precios-hardware
```

La base de datos se guarda en el volumen `precios-data`, de modo que el historial se conserva entre ejecuciones.

### Ejecución periódica con cron

En un servidor Linux, para ejecutarlo cada 6 horas y guardar el log:

```cron
0 */6 * * * docker run --rm --env-file /ruta/al/.env -v precios-data:/app/data monitor-precios-hardware >> $HOME/precios.log 2>&1
```
