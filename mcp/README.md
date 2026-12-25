# MCP « coach »

Petit serveur MCP qui donne à Claude et à Codex un accès en lecture à mon compte
[intervals.icu](https://intervals.icu), lui-même synchronisé avec Garmin Connect,
un accès à mon carnet d'entraînement (lecture et écriture) et aux consignes du
coach, c'est-à-dire les [skills](../skills) de ce repo.

Pour comprendre le système complet, lire d'abord
[la doc principale](../docs/fonctionnement-systeme.md). Cette page ne couvre que le serveur.

```
Montre Garmin → Garmin Connect → intervals.icu → ce MCP (VPS) → Claude, Codex
```

## Outils

Avec `CARNET_DIR`, `get_training_context` renvoie en un appel le profil, le programme,
les séances récentes et prévues, et les stats. C'est le premier outil à appeler.

| Outil | Ce qu'il renvoie |
|---|---|
| `list_activities` | activités sur une période (distance, durée, FC, charge…) |
| `get_activity` | détail d'une activité et ses intervalles détectés |
| `get_activity_streams` | FC, allure, cadence, altitude point par point (sous-échantillonné) |
| `get_wellness` | forme (ctl), fatigue (atl), FC repos, VFC, sommeil, jour par jour |

Avec `CARNET_DIR` :

| Outil | Ce qu'il fait |
|---|---|
| `list_notes` | liste les notes, les plus récentes d'abord |
| `read_note` | contenu d'une note et sa `version` |
| `search_notes` | cherche un texte, sans tenir compte de la casse ni des accents |
| `create_note` | crée une note, refusé si elle existe déjà |
| `edit_note` | remplace un passage présent une seule fois |

Avec `GUIDES_DIR` : `get_coach_guide` renvoie les consignes du coach pour un
sujet (`coach`, `cardio`, `seance`, `methodes`, `nutrition`, `analyse-seances`,
`recherche`).

Règles du carnet :

- aucune suppression, aucun déplacement ni renommage ;
- `edit_note` exige la `version` de la dernière lecture : si la note a changé
  entre-temps, la modification est refusée ;
- seuls les fichiers `.md` et `.csv` (1 Mo au maximum), jamais les fichiers
  cachés ni les liens symboliques.

## Configuration

| Variable | Rôle |
|---|---|
| `INTERVALS_API_KEY` | clé API intervals.icu (Settings > Developer Settings) |
| `INTERVALS_ATHLETE_ID` | id athlète (`i…`), `0` = titulaire de la clé |
| `MCP_SECRET` | si défini : HTTP sur `/mcp/<MCP_SECRET>` ; sinon stdio |
| `PORT` | port HTTP, `8000` par défaut |
| `CARNET_DIR` | optionnel, dossier du carnet : ajoute les outils de notes |
| `GUIDES_DIR` | optionnel, dossier `<sujet>/SKILL.md` : ajoute `get_coach_guide` |

Le secret dans l'URL tient lieu d'authentification : les connecteurs
personnalisés de Claude n'envoient pas d'en-tête, et l'URL ne sort jamais du
compte Claude. En mode HTTP, seuls les avertissements et les erreurs sont
journalisés, pour que l'URL n'apparaisse pas dans les logs de ce serveur.

## Lancer en local

```bash
cd mcp
INTERVALS_API_KEY=… uv run --no-project --with 'mcp>=1.2,<2' --with 'httpx>=0.27' python server.py
```

## Brancher dans Claude

**En local, avec Claude Code** (stdio, rien à héberger) :

```bash
claude mcp add --env INTERVALS_API_KEY=… --transport stdio coach -- uv run --no-project --with 'mcp>=1.2,<2' --with 'httpx>=0.27' python /chemin/vers/coach/mcp/server.py
```

**Sur claude.ai et l'app mobile** (HTTP, serveur hébergé) : dans les réglages,
ajouter un connecteur personnalisé nommé « Coach » avec l'URL `https://<domaine>/mcp/<MCP_SECRET>`.
Cette URL donne accès aux données : la traiter comme un mot de passe.

Exemples de questions :

- « Résume mes sorties de la semaine. »
- « Compare les intervalles de mes deux dernières séances de fractionné. »
- « Est-ce que je récupère bien ? Regarde ma VFC et mon sommeil sur 14 jours. »

## Tests

Depuis la racine du repo :

```bash
uv run --no-project --python 3.12 --with pytest --with 'mcp>=1.2,<2' --with 'httpx>=0.27' python -m pytest -q mcp/tests
```

Les tests de la sauvegarde du carnet demandent Linux : ils sont ignorés sur Mac.
Ne pas créer de `mcp/__init__.py` : il masquerait la bibliothèque Python `mcp`.

## Production

Le nom technique `intervals-mcp` est gardé exprès sur le serveur (projet, dossiers, secrets, image).

- Dokploy, compose raw `intervals-mcp`, service `mcp` (port 8000), réseau `dokploy-network`.
- Secrets sur le VPS : `/etc/dokploy/secrets/intervals-mcp.env` (root, 600), jamais dans ce repo.
- Code livré dans `/etc/dokploy/releases/intervals-mcp/` (version dans `RELEASE`).
- Redéployer : `mcp/scripts/deploy-prod.sh`, avec `INTERVALS_MCP_COMPOSE_ID=…` dans `mcp/.env.deploy` (ignoré par Git).
  Le script livre le dernier commit (serveur et skills) et refuse de partir s'il reste une modification non commitée dans le repo.
- URL : `https://<domaine>/mcp/<secret>`.
- Carnet : dossier `/srv/carnet/vault` de l'hôte monté sur `/carnet`. Il doit exister avant le déploiement (voir `deploy/carnet/`).
- Consignes : les `skills/<sujet>/SKILL.md` du même commit, copiés dans l'image.
- Santé : toute autre URL que `/mcp/<secret>` renvoie 404.
