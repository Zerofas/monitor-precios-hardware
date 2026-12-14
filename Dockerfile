FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/app/data/monitor_precios.db

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py catalogo.json ./

# Usuario sin privilegios y carpeta persistente para la base de datos
RUN useradd --create-home app && mkdir -p /app/data && chown app:app /app/data
USER app
VOLUME ["/app/data"]

CMD ["python", "main.py"]
