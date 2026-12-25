#!/usr/bin/env bash
# Prépare le VPS pour le carnet. À lancer en root sur le VPS, relançable sans risque :
# un secret déjà créé n'est jamais remplacé, et rien n'est affiché.
#   setup.sh prepare                 dossiers et secrets (avant le premier déploiement)
#   setup.sh base NOM CONTENEUR HOTE  crée la base NOM, son accès et ses réglages LiveSync
#   setup.sh client NOM               branche le client du VPS sur la base NOM
# Les adresses de configuration des appareils expirent sous 7 jours : relancer « base » en refait une.
set -euo pipefail
umask 077

SECRETS="${CARNET_SECRETS:-/etc/dokploy/secrets}"
COUCH_ENV="$SECRETS/carnet-couchdb.env"
SYNC_ENV="$SECRETS/carnet-livesync.env"
LIVESYNC_REF="1.0.58"
LIVESYNC_RAW="https://raw.githubusercontent.com/vrtmrz/obsidian-livesync/$LIVESYNC_REF/utils/setup"
LIVESYNC_IMAGE="ghcr.io/vrtmrz/livesync-cli:1.0.58-cli"
DENO_IMAGE="denoland/deno:2.9.10"

rand() { openssl rand -hex "$1"; }

prepare() {
  install -d -m 755 -o root -g root /srv/carnet
  install -d -m 750 -o 10001 -g 10001 /srv/carnet/vault /srv/carnet/livesync
  [ -f "$COUCH_ENV" ] || printf 'COUCHDB_USER=admin\nCOUCHDB_PASSWORD=%s\n' "$(rand 32)" > "$COUCH_ENV"
  [ -f "$SYNC_ENV" ] || printf 'SYNC_USER=carnet\nSYNC_PASSWORD=%s\n' "$(rand 32)" > "$SYNC_ENV"
  echo "Dossiers et secrets prêts."
}

base() {
  local db="$1" cid="$2" host="$3" dir="$SECRETS/carnet-$1"
  # shellcheck disable=SC1090
  . "$COUCH_ENV"; . "$SYNC_ENV"
  install -d -m 700 "$dir"
  [ -f "$dir/passphrase" ] || rand 24 > "$dir/passphrase"
  [ -f "$dir/uri-passphrase" ] || rand 8 > "$dir/uri-passphrase"
  [ -f "$dir/id-code" ] || echo "sls-id-v1:$(rand 32)" > "$dir/id-code"

  # Requête CouchDB depuis le conteneur, identifiants passés par l'entrée standard.
  couch() {
    local method="$1" path="$2" body="${3:-}"
    printf 'user = "%s:%s"\n' "$COUCHDB_USER" "$COUCHDB_PASSWORD" |
      docker exec -i "$cid" curl -s -o /dev/null -w '%{http_code}' -K - -X "$method" \
        -H 'Content-Type: application/json' ${body:+-d "$body"} "http://127.0.0.1:5984$path"
  }
  local code
  code=$(couch GET /_users); [ "$code" = 200 ] || couch PUT /_users > /dev/null
  code=$(couch GET /_users/org.couchdb.user:"$SYNC_USER")
  if [ "$code" = 404 ]; then
    # Corps par l'entrée standard pour ne pas exposer le mot de passe dans la liste des processus.
    printf '{"name":"%s","password":"%s","roles":[],"type":"user"}' "$SYNC_USER" "$SYNC_PASSWORD" |
      docker exec -i "$cid" sh -c 'cat > /tmp/u.json'
    code=$(printf 'user = "%s:%s"\n' "$COUCHDB_USER" "$COUCHDB_PASSWORD" |
      docker exec -i "$cid" curl -s -o /dev/null -w '%{http_code}' -K - -X PUT \
        -H 'Content-Type: application/json' -d @/tmp/u.json "http://127.0.0.1:5984/_users/org.couchdb.user:$SYNC_USER")
    docker exec "$cid" rm -f /tmp/u.json
    [ "$code" = 201 ] || { echo "Création du compte de synchro : HTTP $code" >&2; exit 1; }
  fi
  code=$(couch PUT "/$db"); [[ "$code" =~ ^(201|412)$ ]] || { echo "Création de $db : HTTP $code" >&2; exit 1; }
  code=$(couch PUT "/$db/_security" "{\"admins\":{\"names\":[\"$SYNC_USER\"],\"roles\":[\"_admin\"]},\"members\":{\"names\":[\"$SYNC_USER\"],\"roles\":[\"_admin\"]}}")
  [ "$code" = 200 ] || { echo "Droits de $db : HTTP $code" >&2; exit 1; }

  # Deux adresses de configuration pour les mêmes clés : une interne (client du VPS), une publique (appareils).
  uri() {
    local env; env=$(mktemp)
    { echo "LIVESYNC_HOST=$1"; echo "LIVESYNC_DB=$db"; echo "LIVESYNC_USER=$SYNC_USER"; echo "LIVESYNC_PASS=$SYNC_PASSWORD"
      echo "LIVESYNC_PASSPHRASE=$(cat "$dir/passphrase")"; echo "uri_passphrase=$(cat "$dir/uri-passphrase")"
      echo "id_recovery_code=$(cat "$dir/id-code")"; } > "$env"
    # Le générateur officiel règle une synchro toutes les minutes : on passe en continu (environ 1 s).
    curl -fsSL "$LIVESYNC_RAW/generate_setup_uri.ts" |
      sed -e 's/periodicReplication: true,/liveSync: true,/' -e "s#\"./livesync-commonlib.ts\"#\"$LIVESYNC_RAW/livesync-commonlib.ts\"#" |
      docker run --rm -i --env-file "$env" "$DENO_IMAGE" run --minimum-dependency-age=0 --allow-env - \
      2> "$dir/uri.log" | grep -o 'obsidian://setuplivesync[^ ]*'
    rm -f "$env"
  }
  uri "http://couchdb:5984" > "$dir/uri-interne"
  uri "$host" > "$dir/uri-appareils"
  [ -s "$dir/uri-interne" ] && [ -s "$dir/uri-appareils" ] || { echo "Adresse de configuration non générée, voir $dir/uri.log" >&2; exit 1; }
  echo "Base $db prête."
}

client() {
  local dir="$SECRETS/carnet-$1" data="${LIVESYNC_DATA:-/srv/carnet/livesync}"
  docker run --rm -i --user 10001:10001 -e HOME=/tmp -v "$data:/data" "$LIVESYNC_IMAGE" \
    setup "$(cat "$dir/uri-interne")" < "$dir/uri-passphrase" > /dev/null 2>&1
  grep -Eq '"liveSync": *true' "$data/.livesync/settings.json" || { echo "La synchro continue n'est pas active." >&2; exit 1; }
  echo "Client LiveSync du VPS configuré."
}

"$@"
