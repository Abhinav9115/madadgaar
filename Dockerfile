FROM node:24-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm install --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS base
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY ingestion ./ingestion

FROM base AS importer
ENTRYPOINT ["python","-m","ingestion.fetch"]

FROM base AS app
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng && rm -rf /var/lib/apt/lists/* && useradd --create-home madad && mkdir -p /app/storage /app/data && chown madad:madad /app/storage /app/data
COPY backend ./backend
COPY --from=web /build/dist ./frontend/dist
USER madad
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python","-m","uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8765","--no-access-log","--no-proxy-headers","--ws-max-size","4096","--ws-max-queue","16"]
