# Fly IT Center container. Build from the Fly-IT-Center folder:
#   docker compose -f deploy/docker/compose.yml up -d --build
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ROOJA_DATA=/data ROOJA_COOKIE_SECURE=1
WORKDIR /app
# Optional PyPI mirror: --build-arg PIP_INDEX_URL=https://MIRROR/simple
ARG PIP_INDEX_URL
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY dist dist
# Zip tools can drop file modes; make the program readable, and data private.
RUN chmod -R a+rX /app \
 && useradd --system --uid 10001 --home-dir /data flyit \
 && mkdir /data && chown flyit /data && chmod 700 /data
USER flyit
VOLUME /data
EXPOSE 8701
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8701/api/status', timeout=4)"
# No port is published: only the reverse proxy on the shared Docker network reaches it,
# so the forwarded client address from that proxy can be trusted.
CMD ["python", "-m", "uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8701", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]
