FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cavb ./cavb
ARG GIT_COMMIT=""
ENV GIT_COMMIT=${GIT_COMMIT}
RUN useradd -m -u 1000 bot && mkdir -p /data && chown bot /data
USER bot
CMD ["python", "-m", "cavb.main"]
