FROM python:3.11-slim

RUN useradd --create-home --uid 10001 desk
WORKDIR /app
COPY . /app
RUN mkdir -p /app/data && chown -R desk:desk /app/data
USER desk

ENV HOST=0.0.0.0 PORT=9090 DESK_DATA_DIR=/app/data PYTHONUNBUFFERED=1
EXPOSE 9090
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','9090')+'/api/health',timeout=2)"

CMD ["python", "app/server.py"]
