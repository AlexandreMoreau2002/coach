# Carnet accessible partout : plan d'implémentation

> **Pour les agents :** SOUS-SKILL REQUIS : superpowers:subagent-driven-development. Cocher les étapes au fur et à mesure. Ne jamais utiliser de tiret cadratin ni demi-cadratin. Repo public : ni secret, ni URL réelle, ni identifiant Dokploy, ni contenu du carnet.

**Objectif :** lire et écrire le carnet Obsidian depuis Claude, partout, sans risque de perte.

**Architecture :** les appareils se synchronisent avec CouchDB via LiveSync. Un client LiveSync sur le VPS maintient un dossier de fichiers `.md`, que le MCP existant expose et que Git et restic sauvegardent.

**Technique :** Python 3.12, FastMCP (`mcp<2`), pytest, CouchDB 3, `livesync-cli` 1.0.58, Docker Compose, Dokploy, bash.

Spec : `docs/superpowers/specs/2026-12-24-carnet-livesync-design.md`

## Fichiers

| Fichier | Rôle |
|---|---|
| `carnet.py` | Accès sûr au dossier : chemins, lecture, recherche, écriture atomique |
| `server.py` | Déclare les outils MCP, délègue à `carnet.py` |
| `tests/test_carnet.py` | Tests de `carnet.py` sur un dossier temporaire |
| `deploy/carnet/docker-compose.yml` | CouchDB et client LiveSync |
| `deploy/carnet/couchdb.ini` | Réglages CouchDB (accès, CORS, tailles) |
| `deploy/carnet/backup-carnet.sh` | Commit et push horaires depuis le VPS |
| `scripts/deploy-prod.sh` | Embarque aussi `carnet.py` et les skills du coach |

## Tâche 1 : sauvegarde initiale

- [ ] Archive datée du carnet dans `~/Backups/carnet/`, hors iCloud
- [ ] Copie de travail, comparaison SHA-256 fichier par fichier avec l'original
- [ ] Premier commit, push vers un repo GitHub privé dédié, visibilité vérifiée
- [ ] Clone neuf depuis GitHub, comparé à l'original : aucune différence

## Tâche 2 : outils du carnet dans le MCP

Interface de `carnet.py` (racine lue dans `CARNET_DIR`) :

```python
class Carnet:
    def __init__(self, root: Path): ...
    def list_notes(self, folder: str = "", limit: int = 200) -> list[dict]     # path, modified, size
    def read_note(self, path: str) -> dict                                     # path, content, version
    def search_notes(self, query: str, limit: int = 30) -> list[dict]          # path, line, text
    def create_note(self, path: str, content: str) -> dict                     # path, version
    def edit_note(self, path: str, old_text: str, new_text: str, version: str) -> dict
```

- [ ] Tests d'abord : lecture, tri par date, recherche sans accents ni casse, création refusée si la note existe, modification refusée si la version est périmée ou le passage absent ou multiple
- [ ] Tests de sécurité : `..`, chemin absolu, lien symbolique sortant, dossier caché, extension interdite, tous refusés
- [ ] Test Unicode : un nom stocké en NFD est trouvé avec un chemin NFC, sans doublon
- [ ] Implémentation, puis `uv run --with pytest --with "mcp<2" --with httpx pytest -q` : tout passe
- [ ] Outil `get_coach_guide(topic)` : lit `GUIDES_DIR/<topic>/SKILL.md`, sujets limités à une liste fixe
- [ ] Instructions du serveur : sur « coach » ou une séance, appeler `get_coach_guide`, puis lire `_profil.md` et `_programme.md`
- [ ] Sans `CARNET_DIR`, seuls les outils intervals sont déclarés (le mode local actuel ne change pas)

## Tâche 3 : CouchDB et LiveSync

- [ ] Compose avec CouchDB (256 Mo), client LiveSync (256 Mo, utilisateur 10001), versions figées, aucun port publié
- [ ] Secrets générés sur le VPS, fichiers root 600, jamais affichés
- [ ] Compte de synchro distinct de l'administrateur, limité à ses bases
- [ ] Vérifier : 401 sans identifiants, HTTPS valide, CORS pour `app://obsidian.md` et `capacitor://localhost`

## Tâche 4 : essai sur une base de test

Deux clients en ligne de commande jouent deux appareils, sur une base séparée du vrai carnet.

- [ ] Création, modification, noms accentués et apostrophes dans les deux sens
- [ ] Modification hors ligne des deux côtés : les deux versions restent récupérables
- [ ] Disparition de nombreux fichiers : le client refuse de démarrer
- [ ] Mémoire des deux conteneurs sous leur limite
- [ ] **Arrêt si un point échoue**

## Tâche 5 : carnet réel et MCP en production

- [ ] Copier le carnet sur le VPS, l'envoyer dans sa base, comparer les SHA-256
- [ ] Monter le dossier dans le MCP, régénérer `MCP_SECRET`, déployer
- [ ] Vérifier par HTTP : outils présents, lecture, création, modification, refus des chemins interdits, ancienne URL en 404

## Tâche 6 : sauvegardes continues

- [ ] Clé de déploiement limitée au repo du carnet, commit et push horaires, sans push forcé
- [ ] Dossier ajouté à la sauvegarde restic, échec signalé par l'alerte existante
- [ ] Restauration depuis GitHub, puis depuis restic, comparées au dossier

## Tâche 7 : skills et documentation

- [ ] Skills du coach : connecteur si le carnet local est absent, intervals en premier pour `cardio`, exports manuels en secours
- [ ] `docs/carnet-livesync/fonctionnement.md`, `docs/carnet-livesync/guide-test.md`, `http/carnet-livesync.http`
- [ ] Doc VPS, page Notion du serveur, page Notion des plugins

## Tâche 8 : appareils (Alexandre)

- [ ] iPhone, Mac 1, Mac 2 : nouveau coffre local, plugin LiveSync, configuration
- [ ] Remplacer l'URL du connecteur dans Claude
- [ ] Une fois validé, renommer l'ancien coffre iCloud, conservé au moins 30 jours
