
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 180 --retries 5 -r requirements.txt
RUN useradd --create-home --uid 10001 scheduler
COPY app ./app
COPY scripts ./scripts
COPY tests ./tests
USER scheduler
EXPOSE 8000 8001
CMD ["sh", "-c", "exec uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
