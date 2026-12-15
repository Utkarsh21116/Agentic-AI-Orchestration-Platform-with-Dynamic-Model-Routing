# Stage 1: Build React + TypeScript + Tailwind frontend
FROM node:22-alpine AS frontend-builder

WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# Stage 2: FastAPI + LangGraph backend serving API + built SPA
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/AI-Backend

WORKDIR /app/AI-Backend

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY AI-Backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY AI-Backend/ ./
COPY --from=frontend-builder /build/AI-Backend/frontend_dist ./frontend_dist

# Ensure runtime directories are writable for both root and non-root containers (e.g. HF Spaces UID 1000)
RUN mkdir -p data uploads outputs vector_db && chmod -R 777 data uploads outputs vector_db

EXPOSE 8000

CMD ["sh", "-c", "uvicorn api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
