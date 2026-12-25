#!/usr/bin/env bash
# Versionne le dossier de notes du carnet et le pousse vers un dépôt GitHub privé.
# Lancé chaque heure par cron en root. Rien n'est jamais écrit dans le dossier de notes,
# et la sortie ne contient que des nombres, jamais de nom ni de contenu de note.
#   REMOTE=git@... backup-carnet.sh init   prépare le dépôt séparé (relançable)
#   backup-carnet.sh                       sauvegarde
#   backup-carnet.sh check                 échoue si la dernière réussite date de plus de 3 h
# ACCEPT_DELETIONS=1 valide volontairement une suppression massive.
set -euo pipefail
umask 077

VAULT="${VAULT:-/srv/carnet/vault}"
REPO="${GIT_DIR:-/srv/carnet/git}"
SSH_KEY="${SSH_KEY:-/etc/dokploy/secrets/carnet-deploy-key}"
KNOWN_HOSTS="${KNOWN_HOSTS:-/etc/dokploy/secrets/carnet-known-hosts}"
STATUS_FILE="${STATUS_FILE:-/srv/carnet/last-backup}"
REMOTE="${REMOTE:-}"
ACCEPT_DELETIONS="${ACCEPT_DELETIONS:-0}"
LOCK_FILE="$REPO.lock"
MAX_AGE=10800
ALERT_PREFIX="alerte-suppressions-"
TMP=""

# Aucune variable git héritée de l'appelant ne doit détourner les commandes.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_COMMON_DIR \
  GIT_NAMESPACE GIT_CONFIG GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS

die() { echo "carnet : $*" >&2; exit 1; }

cleanup() { [ -z "$TMP" ] || rm -rf "$TMP"; }
trap cleanup EXIT

# Configuration git isolée : seul notre fichier temporaire est lu, hooks désactivés.
setup_git() {
  TMP=$(mktemp -d)
  printf '[safe]\n\tdirectory = %s\n\tdirectory = %s\n' "$REPO" "$VAULT" > "$TMP/gitconfig"
  export GIT_CONFIG_GLOBAL="$TMP/gitconfig" GIT_CONFIG_NOSYSTEM=1 GIT_ATTR_NOSYSTEM=1
  export GIT_TERMINAL_PROMPT=0
  local key hosts
  printf -v key '%q' "$SSH_KEY"
  printf -v hosts '%q' "UserKnownHostsFile=$KNOWN_HOSTS"
  export GIT_SSH_COMMAND="ssh -F /dev/null -i $key -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o $hosts -o GlobalKnownHostsFile=/dev/null -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15"
}

g() {
  git --git-dir="$REPO" -c core.hooksPath=/dev/null -c core.fsmonitor=false \
    -c core.quotepath=false -c core.autocrlf=false -c core.excludesFile=/dev/null \
    -c core.attributesFile=/dev/null -c diff.ignoreSubmodules=all -c gc.auto=0 "$@"
}

lock() {
  mkdir -p "$(dirname "$LOCK_FILE")"
  exec 9> "$LOCK_FILE"
  flock -n 9 || die "une autre exécution est en cours."
}

settings() {
  g symbolic-ref HEAD refs/heads/main
  g config core.quotepath false
  [ -z "$REMOTE" ] || g config remote.origin.url "$REMOTE"
  mkdir -p "$REPO/info"
  printf '%s\n' '.DS_Store' '.tmp-*' '.livesync/' '.obsidian/workspace*.json' '.trash/' > "$REPO/info/exclude"
  # Priorité sur les .gitattributes du dossier : les fichiers sont gardés à l'octet près.
  echo '* -text -filter -ident -working-tree-encoding' > "$REPO/info/attributes"
}

init() {
  lock
  setup_git
  if [ ! -f "$REPO/HEAD" ]; then
    [ -n "$REMOTE" ] || die "REMOTE est requis pour l'initialisation."
    # Clonage à côté puis renommage : un clone interrompu ne laisse pas de dépôt à moitié fait.
    rm -rf "$REPO.partiel"
    g_clone "$REMOTE" "$REPO.partiel" || die "clonage impossible."
    [ ! -d "$REPO" ] || rmdir "$REPO" || die "le dossier du dépôt existe et n'est pas un dépôt git."
    mv "$REPO.partiel" "$REPO"
  fi
  settings
  echo "carnet : dépôt prêt."
}

g_clone() { git -c core.hooksPath=/dev/null clone -q --bare --template= "$1" "$2"; }

check() {
  local last epoch age
  [ -f "$STATUS_FILE" ] || die "aucune sauvegarde réussie enregistrée."
  last=$(head -n 1 "$STATUS_FILE")
  if [ -z "$last" ] || ! epoch=$(date -d "$last" +%s 2> /dev/null); then
    die "date de dernière réussite illisible."
  fi
  age=$(($(date +%s) - epoch))
  [ "$age" -le "$MAX_AGE" ] || die "dernière sauvegarde réussie il y a $((age / 3600)) h."
  echo "carnet : dernière sauvegarde réussie il y a $((age / 60)) min."
}

# Nombre de fichiers d'une catégorie (A, M, D) entre deux arbres. Un déplacement à l'identique
# n'est pas une disparition.
count_changes() {
  g diff-tree -r -M100% --diff-filter="$1" --name-only -z "$2" "$3" | tr -dc '\0' | wc -c
}

count_files() { g ls-tree -r -z --name-only "$1" | tr -dc '\0' | wc -c; }

count_notes() { g ls-tree -r -z --name-only "$1" | { grep -z -c -i '\.md$' || true; }; }

# Photographie du dossier dans un index neuf : les .gitignore du dossier ne sont pas suivis.
snapshot() {
  local nested
  nested=$(find "$VAULT" -mindepth 2 -name .git -printf x 2> /dev/null) || die "lecture du dossier de notes impossible."
  [ -z "$nested" ] || die "dépôt git imbriqué dans le dossier de notes (${#nested}), rien n'est enregistré."
  # Chaînage par && : bash ignore « set -e » dans un bloc suivi de « || ».
  (
    cd "$VAULT" &&
      export GIT_INDEX_FILE="$TMP/index" &&
      g --work-tree="$VAULT" ls-files -z --others --exclude-from="$REPO/info/exclude" > "$TMP/liste" &&
      g --work-tree="$VAULT" update-index --add --remove -z --stdin < "$TMP/liste" &&
      g write-tree
  ) 2> /dev/null || die "lecture du dossier de notes impossible."
}

commit() {
  local tree="$1" parent="$2"
  GIT_AUTHOR_NAME=carnet-vps GIT_AUTHOR_EMAIL=carnet-vps@localhost \
    GIT_COMMITTER_NAME=carnet-vps GIT_COMMITTER_EMAIL=carnet-vps@localhost \
    g commit-tree "$tree" ${parent:+-p "$parent"} -m "sauvegarde automatique $(date '+%Y-%m-%d %H:%M')"
}

# Jamais de --force : un distant divergé est refusé et signalé.
push() {
  local out
  if ! out=$(g push --porcelain origin "$@" 2>&1); then
    if grep -q '\[rejected\]' <<< "$out"; then
      echo "carnet : le dépôt distant a divergé, intervention manuelle nécessaire." >&2
    else
      printf '%s\n' "$out" >&2
      echo "carnet : envoi impossible, nouvel essai au prochain passage." >&2
    fi
    return 1
  fi
}

# Met de côté une suppression massive sur une branche séparée, sans avancer main.
alert() {
  local tree="$1" parent="$2" missing="$3" ref branch="" base n=1
  while read -r ref; do
    if [ "$(g rev-parse "$ref^{tree}")" = "$tree" ] && [ "$(g rev-parse "$ref^")" = "$parent" ]; then
      branch="$ref"
      break
    fi
  done < <(g for-each-ref --format='%(refname)' "refs/heads/$ALERT_PREFIX*")
  if [ -z "$branch" ]; then
    base="refs/heads/$ALERT_PREFIX$(date '+%Y%m%d-%H%M%S')"
    branch="$base"
    while g show-ref --verify -q "$branch"; do n=$((n + 1)); branch="$base-$n"; done
    g update-ref "$branch" "$(commit "$tree" "$parent")"
  fi
  # main part avec, au cas où un envoi précédent aurait échoué.
  push refs/heads/main:refs/heads/main "$branch:$branch" || true
  die "suppression massive ($missing fichiers disparus), main inchangée, état mis sur la branche ${branch#refs/heads/}. Pour valider : ACCEPT_DELETIONS=1."
}

backup() {
  lock
  [ -d "$VAULT" ] || die "dossier de notes absent."
  [ -f "$REPO/HEAD" ] || die "dépôt non initialisé, lancer la sous-commande init."
  setup_git
  settings

  local head tree old added=0 modified=0 deleted=0 total
  head=$(g rev-parse -q --verify refs/heads/main || true)
  old="${head:-$(g hash-object -t tree -w --stdin < /dev/null)}"
  tree=$(snapshot)

  if [ -n "$head" ] && [ "$(count_notes "$tree")" -eq 0 ] && [ "$(count_notes "$head")" -gt 0 ]; then
    die "plus aucune note .md dans le dossier, rien n'est enregistré."
  fi
  total=$(count_files "$tree")
  if [ -z "$head" ] && [ "$total" -eq 0 ]; then
    echo "carnet : rien à sauvegarder."
    return
  fi

  if [ "$tree" != "$(g rev-parse "$old^{tree}")" ]; then
    added=$(count_changes A "$old" "$tree")
    modified=$(count_changes M "$old" "$tree")
    deleted=$(count_changes D "$old" "$tree")
    if [ "$ACCEPT_DELETIONS" != 1 ] && [ "$deleted" -gt 10 ] \
      && [ $((deleted * 10)) -gt "$(count_files "$old")" ]; then
      alert "$tree" "$head" "$deleted"
    fi
    head=$(commit "$tree" "$head")
    g update-ref refs/heads/main "$head"
  fi

  # Toujours tenter l'envoi : il reprend un échec précédent et vérifie que le distant est à jour.
  push refs/heads/main:refs/heads/main || exit 1
  date -u '+%Y-%m-%dT%H:%M:%SZ' > "$STATUS_FILE.tmp"
  chmod 644 "$STATUS_FILE.tmp"
  mv "$STATUS_FILE.tmp" "$STATUS_FILE"
  echo "carnet : $total fichiers suivis, $added ajoutés, $modified modifiés, $deleted supprimés."
}

case "${1:-}" in
  "") backup ;;
  init) init ;;
  check) check ;;
  *) die "usage : backup-carnet.sh [init|check]" ;;
esac
