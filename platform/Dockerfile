# BuildKit bind mounts keep development files out of the runtime image.
FROM node:22-bookworm-slim AS web
COPY web/ /ui/
RUN cd /ui && npm ci --no-fund --no-audit && npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BFI_DB=/app/data/sentinel.db BFI_DEMO=0 PORT=3000 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY requirements.txt ingestion.py storage.py engine.py api.py care.py documents.py investigation.py workflow.py schema.sql /app/
RUN --mount=type=bind,from=web,source=/ui/dist,target=/assets \
    --mount=type=bind,source=docs,target=/reports \
    pip install --no-cache-dir -r /app/requirements.txt && \
    useradd -r -u 10001 sentinel && mkdir -p /app/data /app/web/dist /app/docs && \
    cp -R /assets/. /app/web/dist/ && cp /reports/policy.json /reports/candidate.json /app/docs/ && \
    chmod -R a+rX /app && chown sentinel /app/data && chmod 700 /app/data
WORKDIR /app
USER sentinel
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/health',timeout=3)"
CMD ["sh","-c","exec python -m uvicorn api:app --host 0.0.0.0 --port \"$PORT\""]
