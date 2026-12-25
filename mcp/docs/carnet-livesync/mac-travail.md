# Brancher le carnet sur le Mac du travail, puis nettoyer l'ancien

Pour situer ce Mac dans la synchro, voir [le fonctionnement du coach](../../../docs/fonctionnement-systeme.md).

But : avoir le nouveau coffre `carnet` (synchronisé par LiveSync) sur ce Mac, et retirer l'ancien coffre iCloud `carnet d'entrainement`. Compter environ 15 minutes.

**À faire avant le 31 décembre 2026 au soir** : l'adresse de configuration expire ensuite (voir « Si ça coince »).

Ordre à respecter : brancher, vérifier, comparer, et seulement après nettoyer.

## Règles

- Ne **jamais** choisir `I am setting this up for the first time`, ni `Initialise or overwrite the remote` : le carnet du serveur serait écrasé.
- Ne **jamais** vider le nouveau coffre pour « repartir de zéro » : la suppression part sur tous les appareils. Pour retirer le carnet de ce Mac, désactiver d'abord LiveSync.
- Ne **jamais** installer LiveSync dans l'ancien coffre iCloud.
- L'adresse, la phrase secrète et l'URL du connecteur ne vont ni dans ce repo (public), ni dans une conversation.

## 1. Récupérer l'adresse et la phrase secrète

Elles sont sur le serveur. Depuis le **Mac perso**, qui a l'accès SSH, copier l'adresse et la ranger dans le gestionnaire de mots de passe :

```bash
ssh vps-ovh-projets 'sudo cat /etc/dokploy/secrets/carnet-carnet/uri-appareils' | tr -d '\n' | pbcopy
```

Puis la phrase secrète :

```bash
ssh vps-ovh-projets 'sudo cat /etc/dokploy/secrets/carnet-carnet/uri-passphrase' | tr -d '\n' | pbcopy
```

Pas besoin de copier la clé SSH du serveur sur le Mac du travail.

## 2. Créer le nouveau coffre

1. Créer le dossier, hors iCloud (pas dans Bureau ni Documents) :

```bash
mkdir -p ~/Obsidian
```

2. Dans Obsidian : créer un **nouveau coffre vide** nommé `carnet`, dans `~/Obsidian`.
3. Réglages, Modules complémentaires : les activer, puis installer et activer **Self-hosted LiveSync**.

## 3. Brancher LiveSync

1. Cliquer sur la notification `Welcome to Self-hosted LiveSync`.
2. `I am adding a device to an existing synchronisation setup`.
3. `Use a Setup URI (Recommended)` : coller l'adresse, puis la phrase secrète.
4. `Test Settings and Continue`. Si l'écran « Mostly Complete: Decision Required » apparaît : `Join this device`.
5. `Restart and Fetch Data`, puis `Overwrite all with remote files` (sans risque, le coffre est vide).
6. Si demandé : `Keep local files even if not on remote`.
7. Réglages du plugin, Sync Settings, Synchronization Method : **Sync Mode sur `LiveSync`**.

## 4. Vérifier

- [ ] `_programme.md` et le dossier `2026/Décembre` sont là.
- [ ] La dernière séance visible sur l'iPhone est là aussi.
- [ ] Une note d'essai créée sur ce Mac arrive sur l'iPhone. La supprimer ensuite.

LiveSync se met en pause quand la fenêtre est cachée : garder Obsidian au premier plan pendant l'arrivée des notes.

## 5. Comparer avec l'ancien coffre

L'ancien coffre a été mis à la corbeille d'iCloud Drive depuis le Mac perso, le 25 décembre 2026. Il a donc peut-être déjà disparu ici. Ce script ne modifie rien. Il liste les notes de l'ancien coffre dont le contenu exact n'existe pas dans le nouveau :

```bash
python3 - <<'PY'
import hashlib
from pathlib import Path

home = Path.home()
old = home / "Library/Mobile Documents/iCloud~md~obsidian/Documents/carnet d'entrainement"
new = home / "Obsidian/carnet"


def notes(root):
    return [p for p in root.rglob("*") if p.is_file()
            and not any(part.startswith(".") for part in p.relative_to(root).parts)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


if not old.is_dir():
    print("Ancien coffre absent : rien à comparer, passer à l'étape 6.")
elif not new.is_dir() or not notes(new):
    print("Nouveau coffre absent ou vide : finir les étapes 2 à 4 d'abord.")
else:
    known = {digest(p) for p in notes(new)}
    missing = [p for p in notes(old) if digest(p) not in known]
    waiting = list(old.rglob(".*.icloud"))
    for p in missing:
        print("À VÉRIFIER :", p.relative_to(old))
    for p in waiting:
        print("PAS TÉLÉCHARGÉE :", p.relative_to(old))
    print(f"{len(missing)} note(s) à vérifier, {len(waiting)} non téléchargée(s).")
PY
```

- **0 et 0** : tout est dans le nouveau coffre.
- **« À VÉRIFIER »** : la note manque, ou elle a changé depuis (normal si elle a été modifiée dans le nouveau coffre). L'ouvrir des deux côtés et recopier à la main ce qui manque **dans le nouveau coffre**.
- **« PAS TÉLÉCHARGÉE »** : ouvrir l'ancien dossier dans le Finder, le télécharger, puis relancer.

## 6. Nettoyer l'ancien coffre

Seulement si les étapes 4 et 5 sont bonnes.

1. Dans Obsidian, « Gérer les coffres » : retirer `carnet d'entrainement` de la liste. Cela ne supprime pas les fichiers.
2. S'il existe encore, dans le Finder : iCloud Drive, Obsidian, mettre **uniquement** `carnet d'entrainement` à la corbeille. Ne pas toucher à `Coffre dev` ni à `Coffre obsidian`.
3. Ne pas vider la corbeille tout de suite : c'est le dernier filet pour une note oubliée.

## 7. Mettre à jour le coach local (si installé sur ce Mac)

1. Chercher les restes de l'ancien chemin :

```bash
grep -rlE "carnet d.entrainement" ~/claude-plugins/coach ~/.codex/skills 2>/dev/null
```

2. S'il y a des résultats dans `coach` : récupérer la dernière version du repo `coach` (`git pull`), une fois les nouveaux chemins poussés depuis le Mac perso.
3. Le chemin doit être `~/Obsidian/carnet`. Dans `.mcp.json`, il est écrit en entier (`/Users/alex/...`) : l'adapter si le nom d'utilisateur de ce Mac est différent.
4. Ouvrir une nouvelle session Claude Code et demander : « coach, lis mon programme ».

Le connecteur « Coach » de Claude est lié au compte : rien à refaire ici si c'est le même compte.

## Si ça coince

| Problème | Solution |
|---|---|
| Adresse expirée | Sur le Mac perso, demander à Claude de refaire l'adresse du carnet (`/srv/scripts/carnet-setup.sh base ...` sur le serveur). Les clés ne changent pas |
| Aucune note n'arrive | Vérifier `Sync Mode : LiveSync`, puis garder Obsidian au premier plan |
| Le réseau du travail bloque la connexion | Essayer en partage de connexion |
| Note effacée par erreur | La retrouver dans l'historique du repo privé `carnet-entrainement` |

## Checklist finale

- [ ] Le nouveau coffre est à jour et synchronisé dans les deux sens
- [ ] Le script de l'étape 5 ne signale plus rien d'inexpliqué
- [ ] L'ancien coffre n'est plus dans Obsidian ni dans iCloud Drive
- [ ] Le coach local lit le nouveau coffre
