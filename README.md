# AI-Infrastructure-Monitor: Pipeline ETL Modular para Monitoreo de Hardware Enterprise (B2B / IA)

![Arquitectura del pipeline](docs/arquitectura.svg)

**AI-Infrastructure-Monitor** es una solución de automatización ETL (Extract, Transform, Load) diseñada como prueba de concepto para el monitoreo, la persistencia histórica y el análisis de precios de hardware de alto rendimiento orientado a Inteligencia Artificial y servidores (GPUs de grado de estación de trabajo, procesadores AMD EPYC de alta densidad de núcleos, almacenamiento Enterprise PCIe 5.0 y memoria RAM ECC con registro).

> **Contexto:** Este proyecto es un ejercicio de arquitectura de software limpia, enfocado en ingeniería de datos, robustez del scraping frente a cambios y protecciones anti-bot, consumo optimizado de LLMs de código abierto a través de API y diseño desacoplado. En un entorno empresarial real, la adquisición de infraestructura de este calibre se gestiona mediante integraciones API directas (EDI) o contratos con mayoristas tecnológicos (ej. Arrow, Tech Data, Ingram Micro). Aquí se emplea el web scraping como fuente de datos accesible para alimentar el pipeline.

El pipeline orquesta de extremo a extremo la adquisición de datos con un scraper robusto frente a mitigaciones anti-bot, la persistencia indexada en una capa relacional y la inferencia a través de la API de **Groq (usando Llama 3.3 70B)** para ejecutar análisis exclusivamente financieros. Ante ventanas de oportunidad, el sistema envía alertas enriquecidas a Discord mediante webhooks.

---

## Arquitectura del Sistema (Diseño Modular Basado en Capas)

El diseño del proyecto se rige bajo principios de alta cohesión y bajo acoplamiento, segmentando las responsabilidades de procesamiento de datos en módulos independientes:

* **`scraper.py` (Capa de Extracción Resiliente):** Módulo encargado de la ingesta de datos brutos. Utiliza `cloudscraper` para gestionar los desafíos anti-bot (WAF) emulando un navegador real. Implementa una **estrategia de degradación en cascada de 3 niveles** que garantiza que los cambios en la interfaz de usuario (UI) no interrumpan el flujo de datos.
* **`database.py` (Capa de Persistencia Transaccional):** Motor relacional ligero basado en **SQLite**. Abstrae la conexión, inserción segura mediante consultas parametrizadas (prevención de inyección SQL) y la recuperación analítica del precio mínimo histórico de los productos en ventanas móviles de tiempo.
* **`ia_analyst.py` (Capa de Inferencia):** Integra el SDK oficial de **Groq** para interactuar con el modelo abierto `llama-3.3-70b-versatile`. Procesa los lotes consolidados de datos del mercado y el histórico de la base de datos bajo un formateo JSON estricto mediante directivas de sistema.
* **`notificador.py` (Capa de Alertas y Desacoplamiento):** Módulo encargado de estructurar y transmitir los payloads hacia la API de Webhooks de Discord. Está aislado para asegurar que un fallo en los servicios de mensajería externos no comprometa la ejecución del pipeline principal.
* **`main.py` (Orquestador Central):** El punto de entrada del sistema. Coordina secuencialmente las fases del pipeline ETL, administrando los tiempos de ejecución mediante técnicas de *jitter* (esperas aleatorias) para respetar los límites de peticiones (*rate limiting*).

---

## Características Técnicas Destacadas

### 1. Extracción Semántica en 3 Niveles
El motor de scraping no depende estrictamente de selectores visuales volátiles. Se ejecuta bajo un esquema de tolerancia a fallos estructurado:
1.  **Nivel 1 (Semántico - JSON-LD):** Inspecciona bloques `application/ld+json` mediante un algoritmo de búsqueda recursiva case-insensitive, localizando objetos basados en la especificación *Schema.org/Product* y extrayendo metadatos limpios directamente de la web.
2.  **Nivel 2 (Metadatos - OpenGraph/Twitter):** Si el JSON-LD está ausente o corrupto, el scraper lee las etiquetas de indexación para buscadores (`og:title`, `product:price:amount`, etc.).
3.  **Nivel 3 (Análisis DOM - CSS/Regex Fallback):** Como última línea de defensa, aplica selectores de clases relativas combinados con expresiones regulares para capturar precios con formato de moneda europeo.

### 2. Base de Datos Optimizada para Lecturas Analíticas
La base de datos local no es un simple almacén plano. Implementa mejoras de indexación:
* **Índices Compuestos:** Se genera el índice `idx_spec_fecha` sobre `(categoria_spec, fecha DESC)` para acelerar las consultas agregadas que involucran filtros temporales e históricos por categorías.
* **Prevención de inyección SQL:** Todas las inserciones y búsquedas utilizan consultas preparadas y parametrizadas con placeholders (`?`).

### 3. Inferencia de IA Orientada a Negocio y Salida Determinista
El uso de LLMs dentro del flujo está optimizado para evitar alucinaciones y sobrecostes de tokens:
* **Inferencia Unificada por Lotes:** En lugar de realizar una llamada de API por cada producto, se consolida un lote en memoria y se envía en un único *payload* a Groq.
* **Modo JSON Estricto:** Se activa el parámetro `response_format={"type": "json_object"}` para obligar al modelo a responder exclusivamente con la estructura JSON requerida, permitiendo la deserialización directa en diccionarios de Python.
* **Estrategia de Backoff:** Implementa un bucle de reintentos con retrasos controlados ante saturaciones temporales de cuota en la API o fallos de red.

---

## Instalación y Configuración

### 1. Requisitos Previos
* Python 3.10 o superior.
* Una clave de API activa de [Groq Console](https://console.groq.com/).
* Un Webhook configurado en tu servidor de Discord (opcional, para recibir las alertas).

### 2. Clonación y Entorno Virtual

```bash
git clone https://github.com/Zerofas/AI-Infrastructure-Monitor.git
cd AI-Infrastructure-Monitor

# Creación del entorno virtual
python3 -m venv venv

# Activación del entorno
# En Linux/macOS:
source venv/bin/activate
# En Windows (CMD):
# venv\Scripts\activate.bat
# En Windows (PowerShell):
# .\venv\Scripts\Activate.ps1

# Instalación de dependencias
pip install -r requirements.txt
```

### 3. Variables de Entorno
Copia el archivo de ejemplo y rellena tus claves (el archivo `.env` está excluido del control de versiones):

```bash
cp .env.example .env
```

| Variable | Obligatoria | Descripción |
| --- | --- | --- |
| `GROQ_API_KEY` | Sí | Clave de API de Groq para la inferencia con Llama 3.3 70B. |
| `DISCORD_WEBHOOK_URL` | No | URL del webhook de Discord. Si no se define, las alertas se omiten. |

### 4. Ejecución

```bash
python main.py
```

La base de datos SQLite (`monitor_precios.db`) se crea automáticamente en la primera ejecución.
