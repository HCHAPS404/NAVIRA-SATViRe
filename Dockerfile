FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir "darts>=0.29.0" "pytorch-lightning>=2.1.0"

COPY backend /app/backend
COPY anexos/D_modelo_tft /app/anexos/D_modelo_tft
COPY alerting /app/alerting

RUN pip install --no-cache-dir -e /app/anexos/D_modelo_tft

ENV PYTHONPATH=/app/backend:/app
ENV PORT=8000

EXPOSE 8000

CMD ["gunicorn", "--factory", "-b", "0.0.0.0:8000", "satvire.app:create_app"]
