#!/usr/bin/env bash
# Déploie le commit courant sur le VPS (Dokploy, compose raw « intervals-mcp »).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Valeurs propres au serveur : .env.deploy à la racine, jamais versionné (voir README).
if [ -f "$ROOT/.env.deploy" ]; then . "$ROOT/.env.deploy"; fi
COMPOSE_ID="${INTERVALS_MCP_COMPOSE_ID:?à définir dans .env.deploy}"
RELEASE_DIR="/etc/dokploy/releases/intervals-mcp"
# Dépôt local des consignes du coach, embarquées dans l'image.
COACH_DIR="${COACH_DIR:-$HOME/claude-plugins/coach}"
TOPICS=(coach cardio seance methodes nutrition analyse-seances recherche)

if [ -n "$(git -C "$ROOT" status --porcelain -- server.py carnet.py deploy)" ]; then
  echo "Modifications non commitées dans server.py, carnet.py ou deploy/ : commite avant de déployer." >&2
  exit 1
fi

GUIDES=("${TOPICS[@]/#/skills/}")
CHANGES="$(git -C "$COACH_DIR" status --porcelain -- "${GUIDES[@]}")"
if [ -n "$CHANGES" ]; then
  echo "Guides non commités dans $COACH_DIR : commite avant de déployer." >&2
  exit 1
fi

cd "$ROOT"
SHA="$(git rev-parse --short HEAD)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir "$TMP/release"
git archive HEAD server.py carnet.py deploy | tar -x -C "$TMP/release"
for topic in "${TOPICS[@]}"; do
  mkdir -p "$TMP/release/deploy/guides/$topic"
  git -C "$COACH_DIR" show "HEAD:./skills/$topic/SKILL.md" > "$TMP/release/deploy/guides/$topic/SKILL.md"
done
echo "$SHA" > "$TMP/release/RELEASE"
COPYFILE_DISABLE=1 tar --no-xattrs -czf "$TMP/release.tgz" -C "$TMP/release" .

python3 - "$ROOT/deploy/docker-compose.prod.yml" "$COMPOSE_ID" > "$TMP/compose.json" <<'PY'
import json, sys
print(json.dumps({"composeId": sys.argv[2], "composeFile": open(sys.argv[1]).read(), "sourceType": "raw"}))
PY

scp -q "$TMP/release.tgz" vps-ovh-projets:/tmp/intervals-mcp.tgz
scp -q "$TMP/compose.json" vps-ovh-projets:/tmp/intervals-mcp-compose.json
ssh vps-ovh-projets "set -e
  sudo rm -rf $RELEASE_DIR.new && sudo mkdir -p $RELEASE_DIR.new
  sudo tar -xzf /tmp/intervals-mcp.tgz -C $RELEASE_DIR.new
  sudo rm -rf $RELEASE_DIR && sudo mv $RELEASE_DIR.new $RELEASE_DIR
  rm -f /tmp/intervals-mcp.tgz
  curl -sf -o /dev/null -H @\$HOME/.dokploy-api.header -H 'Content-Type: application/json' \
    -X POST http://localhost:3000/api/compose.update -d @/tmp/intervals-mcp-compose.json
  rm -f /tmp/intervals-mcp-compose.json
  curl -sf -o /dev/null -H @\$HOME/.dokploy-api.header -H 'Content-Type: application/json' \
    -X POST http://localhost:3000/api/compose.deploy -d '{\"composeId\":\"$COMPOSE_ID\"}'"

echo "Déploiement $SHA lancé."
