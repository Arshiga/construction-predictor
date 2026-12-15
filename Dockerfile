FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_ENV=production \
    FLASK_APP=run:app \
    PORT=10000

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY migrations ./migrations
COPY templates ./templates
COPY static ./static
COPY config.py gunicorn_config.py run.py train_models.py ./
COPY data/material_rates.json data/sample_data.csv ./data/

# Train matching ML artifacts during image build, then remove raw training CSV
RUN python train_models.py && rm -f data/sample_data.csv train_models.py

RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:10000/health')" || exit 1

CMD ["sh", "-c", "flask db upgrade && exec gunicorn run:app --config gunicorn_config.py"]
