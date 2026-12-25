# Fusion d'intervals-mcp dans coach : plan d'implémentation

> **Pour les agents :** SOUS-SKILL REQUIS : superpowers:subagent-driven-development, tâche par tâche. N'utiliser ni tiret cadratin ni tiret demi-cadratin. Ne jamais afficher ni commiter un secret, l'URL du MCP ou l'adresse du serveur.

**Objectif :** un seul repo `coach` (skills, MCP, doc), un MCP nommé « coach », puis suppression de l'ancien repo.

**Architecture :** `git subtree` importe la branche `feat/carnet-livesync` dans `mcp/` avec son historique. Le script de déploiement prend skills et serveur dans le même commit. La structure livrée sur le serveur ne change pas.

**Stack :** Python 3.12, `mcp>=1.2,<2`, `httpx>=0.27`, pytest, Docker, Dokploy (compose raw).

## Contraintes globales

- Ne pas toucher au carnet, à LiveSync, à CouchDB, aux sauvegardes ni à `/srv/carnet/vault`.
- Même secret, même URL, mêmes noms d'outils.
- Noms techniques gardés : projet Dokploy, `/etc/dokploy/releases/intervals-mcp`, `/etc/dokploy/secrets/intervals-mcp.env`, image `intervals-mcp`, sous-domaine, variables `INTERVALS_*`.
- « intervals.icu » reste le nom du service de stats.
- Pas de `mcp/__init__.py` : ce fichier masquerait la bibliothèque Python `mcp`.
- Trois accords à demander : pousser, déployer, supprimer.
- Dans le repo `config`, ne commiter que `.claude/docs/vps-ovh.md` et le pointeur `claude-plugins/coach`. Jamais `.codex/config.toml` : ses modifications locales contiennent un jeton.

## État de départ (vérifié le 25/12/2026)

- `coach` : `main` à `2a5bb7d`, propre et poussé.
- `intervals-mcp` : `feat/carnet-livesync` à `5a0c361`, propre et poussé. `main` (`883ab66`) est entièrement contenue dedans. Ni tag, ni stash, ni issue, ni PR, ni fork, ni webhook.
- Production : version `5a0c361`, fichiers et skills identiques aux commits locaux.
- Fichiers ignorés de l'ancien dossier : `.env.deploy` et `.pytest_cache/`.

### Tâche 1 : importer le MCP

**Fichiers :** créer `mcp/` ; copier `mcp/.env.deploy` (ignoré par Git).

- [ ] Commiter ce plan, car `git subtree` exige un dossier propre :

```bash
cd ~/claude-plugins/coach
git add docs/superpowers/plans/2026-12-25-fusion-intervals-mcp.md
git commit -m "docs: plan de fusion du MCP dans coach"
git subtree add --prefix=mcp ~/Desktop/dev/intervals-mcp feat/carnet-livesync
```

- [ ] Vérifier l'import. Attendu : deux codes 0, puis deux empreintes identiques.

```bash
git merge-base --is-ancestor 5a0c361 HEAD; echo $?
git merge-base --is-ancestor 883ab66 HEAD; echo $?
git rev-parse HEAD:mcp
git -C ~/Desktop/dev/intervals-mcp rev-parse '5a0c361^{tree}'
```

- [ ] Copier la config locale. Attendu : la règle `.env.*` de `mcp/.gitignore` s'affiche et `git status` reste vide.

```bash
cp -p ~/Desktop/dev/intervals-mcp/.env.deploy mcp/.env.deploy
git check-ignore -v mcp/.env.deploy
git status --short
```

### Tâche 2 : déployer depuis un seul repo

**Fichiers :** modifier `mcp/scripts/deploy-prod.sh`.

- [ ] Remplacer le bloc qui va de `ROOT=` à la ligne avant `echo "$SHA" >` par :

```bash
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(git -C "$ROOT" rev-parse --show-toplevel)"
if [ -f "$ROOT/.env.deploy" ]; then . "$ROOT/.env.deploy"; fi
COMPOSE_ID="${INTERVALS_MCP_COMPOSE_ID:?à définir dans mcp/.env.deploy}"
RELEASE_DIR="/etc/dokploy/releases/intervals-mcp"
TOPICS=(coach cardio seance methodes nutrition analyse-seances recherche)

if [ -n "$(git -C "$REPO" status --porcelain)" ]; then
  echo "Modifications non commitées dans $REPO : commite avant de déployer." >&2
  git -C "$REPO" status --short >&2
  exit 1
fi

cd "$REPO"
SHA="$(git rev-parse --short HEAD)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir "$TMP/release"
git archive HEAD:mcp server.py carnet.py deploy | tar -x -C "$TMP/release"
for topic in "${TOPICS[@]}"; do
  mkdir -p "$TMP/release/deploy/guides/$topic"
  git show "HEAD:skills/$topic/SKILL.md" > "$TMP/release/deploy/guides/$topic/SKILL.md"
done
```

- [ ] Tester avec de faux `ssh` et `scp` placés en tête du `PATH`. Attendu : code 1 tant que le script n'est pas commité, code 0 ensuite, et une archive identique aux fichiers en production.
- [ ] Commiter : `feat(mcp): déployer skills et serveur depuis le même repo`.

### Tâche 3 : renommer le MCP en « coach »

**Fichiers :** `mcp/server.py`, `mcp/tests/test_server.py`, `mcp/README.md`, `mcp/http/carnet-livesync.http`, `mcp/docs/carnet-livesync/*.md`, `skills/{coach,cardio,seance,nutrition,analyse-seances}/SKILL.md`, `README.md`.

- [ ] Ajouter le test dans `mcp/tests/test_server.py` et le voir échouer :

```python
def test_server_name(load, tmp_path):
    assert load(tmp_path).mcp.name == "coach"
```

- [ ] Dans `mcp/server.py` : `"intervals-icu"` devient `"coach"` ; « l'activité intervals du jour » devient « l'activité Garmin du jour » ; « Si intervals est indisponible » devient « Si intervals.icu est indisponible ».
- [ ] Dans les skills et les docs : « connecteur « Intervals » » devient « connecteur « Coach » ». « intervals » seul, quand il désigne les stats, devient « intervals.icu ».
- [ ] Lancer les tests en parallèle. Attendu : 71 réussis sur Mac, et les 28 tests réservés à Linux réussis dans un conteneur Docker local.

```bash
cd ~/claude-plugins/coach
for t in server carnet; do
  uv run --no-project --python 3.12 --with pytest --with 'mcp>=1.2,<2' --with 'httpx>=0.27' \
    python -m pytest -q -p no:cacheprovider mcp/tests/test_$t.py &
done
docker run --rm -v "$PWD/mcp:/src:ro" python:3.12 sh -c \
  'pip install -q pytest && cp -r /src /tmp/mcp && cd /tmp/mcp && pytest -q tests/test_backup_carnet.py' &
wait
```

- [ ] Relire chaque résultat de `git grep -niE intervals` : il ne doit rester que le service intervals.icu, les noms techniques et les plans datés.
- [ ] `claude plugin validate .`, puis une nouvelle session Claude Code qui liste les skills `coach:*`.
- [ ] Commiter : `feat(mcp): renommer le MCP en coach`.

### Tâche 4 : contrôle des secrets, puis premier push

- [ ] Chercher dans tout l'historique les valeurs réelles : URL du MCP, `MCP_SECRET`, clé API, id athlète, composeId, mots de passe CouchDB, adresse du serveur. N'afficher que des noms et des nombres. Attendu : aucun trouvé.
- [ ] **ACCORD 1 : pousser `coach` sur GitHub.**

### Tâche 5 : déployer avec retour arrière prêt

- [ ] Sauvegarder la version actuelle sur le serveur :

```bash
ssh vps-ovh-projets 'sudo cp -a /etc/dokploy/releases/intervals-mcp ~/intervals-mcp-avant-fusion && sudo docker tag intervals-mcp:latest intervals-mcp:avant-fusion'
```

- [ ] **ACCORD 2 : déployer**, puis `mcp/scripts/deploy-prod.sh`.
- [ ] Vérifier : `RELEASE` égal au commit, conteneur démarré, racine en 404, `serverInfo.name` égal à `coach`, 11 outils, `get_training_context` qui répond, skills du serveur identiques au repo.
- [ ] En cas de problème, revenir en arrière puis relancer `compose.deploy` par l'API Dokploy :

```bash
ssh vps-ovh-projets 'sudo mv /etc/dokploy/releases/intervals-mcp ~/intervals-mcp-echec && sudo cp -a ~/intervals-mcp-avant-fusion /etc/dokploy/releases/intervals-mcp'
```

### Tâche 6 : Codex et Claude

- [ ] Codex : `[mcp_servers.intervals]` devient `[mcp_servers.coach]` dans `~/.codex/config.toml`. Même changement de nom dans `~/.codex/skills/{coach,seance,analyse-seances,coach-entrainement}/SKILL.md` et dans le commentaire de `~/.config/coach-mcp/run.sh`. Le fichier `url` ne bouge pas.
- [ ] Vérifier dans une vraie session Codex : profil, programme, dernière activité.
- [ ] Claude : guider Alexandre pour renommer le connecteur, ou l'ajouter sous le nom « Coach » avec la même URL avant de retirer l'ancien. C'est Alexandre qui colle l'URL.
- [ ] Alexandre teste sur Mac et iPhone. Une note d'essai est créée via le MCP, il la voit dans Obsidian et la supprime lui-même.

### Tâche 7 : documentation

- [ ] Réviser `docs/fonctionnement-systeme.md` en entier : trois repos au lieu de quatre, rôles (skills = méthode, MCP = accès, `.md` = mémoire, Obsidian = app), deux parcours complets (salle, course), modification et déploiement depuis `coach`, actions d'Alexandre bien visibles.
- [ ] Vérifier chaque affirmation dans le code ou sur le serveur, le rendu de chaque schéma Mermaid et chaque lien. Faire relire par un sous-agent `sonnet`.
- [ ] Mettre à jour `README.md`, `mcp/README.md` et `mcp/docs/carnet-livesync/` (`fonctionnement.md`, `guide-test.md`, `mac-travail.md`) avec des liens vers la doc principale.
- [ ] Mettre à jour `~/.claude/docs/vps-ovh.md`, `infra-serveur.md` du repo quest, et les pages Notion « Serveur OVH », « Claude », « Plugin Claude : coach » et « intervals-mcp » (marquée comme fusionnée, pas supprimée).
- [ ] Contrôler les secrets, puis pousser `coach` et le commit limité du repo `config` (couvert par l'accord 1 s'il le précise).

### Tâche 8 : nettoyage

- [ ] Montrer les preuves : commits `5a0c361` et `883ab66` présents dans `origin/main` de `coach` ; aucun fichier de l'ancien dossier absent de `mcp/` ; aucune référence active à l'ancien chemin ; déploiement réussi.
- [ ] **ACCORD 3 : supprimer.** `gh` n'a pas le droit `delete_repo` : Alexandre lance `gh auth refresh -h github.com -s delete_repo`, ou supprime le repo depuis Settings.
- [ ] Supprimer uniquement `AlexandreMoreau2002/intervals-mcp`, puis mettre `~/Desktop/dev/intervals-mcp` à la corbeille par le Finder, sans la vider.
- [ ] Vérifier que `coach` et `carnet-entrainement` existent toujours et que le MCP répond.
