# intervals-mcp

Petit serveur MCP qui donne à Claude un accès en lecture à mon compte
[intervals.icu](https://intervals.icu), lui-même synchronisé avec Garmin Connect.

```
Montre Garmin → Garmin Connect → intervals.icu → ce MCP (VPS) → Claude
```

## Outils

| Outil | Ce qu'il renvoie |
|---|---|
| `list_activities` | activités sur une période (distance, durée, FC, charge…) |
| `get_activity` | détail d'une activité et ses intervalles détectés |
| `get_activity_streams` | FC, allure, cadence, altitude point par point (sous-échantillonné) |
| `get_wellness` | forme (ctl), fatigue (atl), FC repos, VFC, sommeil, jour par jour |

## Configuration

| Variable | Rôle |
|---|---|
| `INTERVALS_API_KEY` | clé API intervals.icu (Settings > Developer Settings) |
| `INTERVALS_ATHLETE_ID` | id athlète (`i…`), `0` = titulaire de la clé |
| `MCP_SECRET` | si défini : HTTP sur `/mcp/<MCP_SECRET>` ; sinon stdio |

Le secret dans l'URL tient lieu d'authentification : les connecteurs
personnalisés de Claude n'envoient pas d'en-tête, et l'URL ne sort jamais du
compte Claude.

## Lancer en local

```bash
INTERVALS_API_KEY=… uv run --script server.py
```

## Production

- Dokploy, compose raw `intervals-mcp`, service `mcp` (port 8000), réseau `dokploy-network`.
- Secrets sur le VPS : `/etc/dokploy/secrets/intervals-mcp.env` (root, 600), jamais dans ce repo.
- Code livré dans `/etc/dokploy/releases/intervals-mcp/` (version dans `RELEASE`).
- Redéployer : `INTERVALS_MCP_COMPOSE_ID=… scripts/deploy-prod.sh`.
- Santé : toute autre URL que `/mcp/<secret>` renvoie 404.
