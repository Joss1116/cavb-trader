# Contexto de build: raiz del repo (ver docker-compose.yml)
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
WORKDIR /app
COPY bot/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot/cavb ./cavb
COPY cbot/CAVB.Spotware.algo ./cbot/CAVB.Spotware.algo
ARG GIT_COMMIT=""
ENV GIT_COMMIT=${GIT_COMMIT}
RUN useradd -m -u 1000 bot && mkdir -p /data && chown bot /data
USER bot
CMD ["python", "-m", "cavb.main"]
