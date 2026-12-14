# Image du MCP intervals.icu : un seul fichier Python, servi en HTTP sur /mcp/<MCP_SECRET>.
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "mcp>=1.2,<2" "httpx>=0.27" \
 && useradd --system --uid 10001 app
COPY server.py .
USER app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
EXPOSE 8000
CMD ["python", "server.py"]
