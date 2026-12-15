FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.txt
COPY amazon ./amazon
COPY scraper_utils ./scraper_utils
COPY schema_fields.py mcp_server.py config.py cache.py egress.py fastjson.py identity_pool.py scraper_errors.py ./
RUN chmod -R a+rX /app
USER 65532:65532
EXPOSE 8769
CMD ["python", "mcp_server.py"]
