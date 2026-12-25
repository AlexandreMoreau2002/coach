# Image du MCP (intervals.icu, carnet, consignes du coach), servi en HTTP sur /mcp/<MCP_SECRET>.
# Les guides deploy/guides/ sont ajoutés à la release par scripts/deploy-prod.sh.
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "mcp>=1.2,<2" "httpx>=0.27" \
 && useradd --system --uid 10001 app
COPY server.py carnet.py ./
RUN --mount=type=bind,source=deploy,target=/ctx \
    for topic in coach cardio seance methodes nutrition analyse-seances recherche; do \
      test -s "/ctx/guides/$topic/SKILL.md" \
        || { echo "Guide manquant : deploy/guides/$topic/SKILL.md (construire avec scripts/deploy-prod.sh)." >&2; exit 1; }; \
    done \
 && cp -r /ctx/guides /app/guides \
 && chmod -R a+rX /app/guides
USER app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
EXPOSE 8000
CMD ["python", "server.py"]
