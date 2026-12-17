FROM node:22-bookworm-slim AS web
WORKDIR /ui
COPY web/package*.json ./
RUN npm ci --no-fund --no-audit
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BFI_DB=/app/data/sentinel.db BFI_DEMO=0 PORT=3000
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd -r -u 10001 sentinel && mkdir /app/data && chown sentinel /app/data
COPY --chown=sentinel ingestion.py storage.py engine.py api.py schema.sql ./
COPY --from=web --chown=sentinel /ui/dist ./web/dist
USER sentinel
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/health',timeout=3)"
CMD ["sh","-c","exec python -m uvicorn api:app --host 0.0.0.0 --port \"$PORT\""]
