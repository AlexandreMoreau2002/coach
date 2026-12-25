# Coach - Plugin d'entrainement personnel

Plugin Claude Code et Codex pour Alexandre Moreau.
Versionne dans [github.com/AlexandreMoreau2002/coach](https://github.com/AlexandreMoreau2002/coach).

---

## Ce que c'est

Le coach lit ton carnet Obsidian et t'aide à planifier tes entraînements. Avant de préparer une séance, il te pose trois questions. Pour un bilan, il commence par lire la séance.

**Comment tout s'articule (Claude, Codex, synchro, sauvegardes, pannes) : [docs/fonctionnement-systeme.md](docs/fonctionnement-systeme.md).**

Ce dépôt contient tout le système :

| Dossier | Contenu |
|---|---|
| `skills/` | La méthode du coach |
| `mcp/` | Le connecteur « Coach » (serveur MCP), ses tests et son déploiement : [mcp/README.md](mcp/README.md) |
| `docs/` | La doc du système complet |

---

## Installation

### Claude Code

```bash
claude plugins marketplace add AlexandreMoreau2002/coach
claude plugins install coach
```

### Codex

```bash
codex plugin marketplace add AlexandreMoreau2002/coach
```

Puis redemarre Codex. Le plugin expose ses skills via `.codex-plugin/plugin.json`.

Fallback manuel si la commande marketplace n'est pas disponible sur une vieille version de Codex :

```bash
git clone https://github.com/AlexandreMoreau2002/coach ~/.codex/coach
mkdir -p ~/.agents/skills
ln -sfn ~/.codex/coach/skills ~/.agents/skills/coach
```

---

## Comment l'utiliser

### Depuis n'importe où

Dans Claude Code :

```text
/coach
```

Dans Codex CLI, les slash commands custom de plugins ne sont pas exposees dans le popup `/` pour l'instant. Appelle le skill en langage naturel :

```text
coach
```

ou :

```text
Lance mon coach d'entrainement.
```

Tu peux lui demander de :
- **Creer une seance** adaptee a ton etat du jour
- **Reflechir sur un theme** (technique, exercice, methode)
- **Revoir ta planification** (cycle, semaine, objectifs)

### Depuis Claude sur iPhone

Active le connecteur « Coach » et dis « coach ». Sans carnet local, le coach lit et écrit les notes par les outils du connecteur et lit les activités sur intervals.icu.

### Depuis ton carnet Obsidian

Ouvre une conversation Claude dans le dossier du carnet : le `CLAUDE.md` declenche `/coach` automatiquement.

---

## Skills inclus

| Skill | Rôle |
|-------|------|
| `coach` | Point d'entree - check-in + routing |
| `seance` | Cree les fichiers de seance Obsidian au bon format |
| `analyse-seances` | Lit et resume les 5 dernieres seances du carnet |
| `cardio` | Analyse une course, un trail ou une marche (intervals.icu, export Garmin en secours) |
| `nutrition` | Suivi des repas et des macros |
| `methodes` | Knowledge base des techniques d'entraînement |
| `recherche` | Recherche scientifique validee (WebSearch) |

---

## Structure du carnet Obsidian

```
~/Obsidian/carnet/
|-- CLAUDE.md              # auto-declenche /coach
|-- _profil.md             # ton profil permanent
|-- _programme.md          # ton cycle actuel
|-- _templates/
|   |-- force.md
|   |-- grimpe.md
|   `-- polyvalent.md
`-- YYYY/Mois/JJ.MM.YYYY - [type].md
```

Les fichiers prefixes `_` sont toujours lus en premier par le coach.

---

## Mise à jour des skills

Edite directement les fichiers dans `coach/skills/`, puis committe dans ce repo. Aucune reinstallation n'est necessaire pour une installation locale : les fichiers sont relus à la session suivante.

Pour Claude sur iPhone et Codex, il faut aussi redéployer avec `mcp/scripts/deploy-prod.sh` : voir [la doc](docs/fonctionnement-systeme.md#le-piège--un-skill-existe-à-deux-endroits).
