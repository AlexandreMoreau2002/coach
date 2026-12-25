#!/usr/bin/env bash
# Passage horaire en root sur le VPS : relance le client LiveSync s'il ne surveille plus
# les fichiers, puis sauvegarde le carnet sur GitHub.
set -uo pipefail

cid=$(docker ps -aq --filter label=com.docker.compose.service=livesync --filter label=com.docker.compose.project="${CARNET_PROJECT:?}" | head -n 1)
if [ -z "$cid" ]; then
  echo "carnet : client LiveSync introuvable." >&2
else
  started=$(docker inspect "$cid" --format '{{.State.StartedAt}}')
  # Le client peut perdre la surveillance des fichiers sans s'arrêter : seule trace, son journal.
  # Pas de « grep -q » : il coupe le tube et pipefail ferait passer la panne pour un succès.
  if [ "$(docker inspect "$cid" --format '{{.State.Running}}')" != true ] ||
    docker logs --since "$started" "$cid" 2>&1 | grep 'Fatal watcher error' > /dev/null; then
    echo "carnet : client LiveSync en panne, redémarrage." >&2
    docker restart "$cid" > /dev/null
  fi
fi

exec "$(dirname "$0")/backup-carnet.sh"
