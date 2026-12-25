# Le carnet accessible partout : comment ça marche

État au 2026-12-24. Le serveur, les outils et les sauvegardes sont en place et vérifiés avec un second appareil simulé. **Restent à vérifier : le plugin sur l'iPhone et les Mac, et l'usage dans l'app Claude mobile.**

## L'idée, comme à un enfant

Ton carnet d'entraînement, c'est un cahier. Tu veux le même cahier sur ton iPhone et sur tes deux Mac, et tu veux que ton coach (Claude) puisse le lire et y écrire.

- Chaque appareil a **sa propre copie** du cahier. Tu peux écrire même sans réseau.
- Une **boîte aux lettres** au milieu (CouchDB, sur ton serveur) reçoit les changements et les redistribue. Ils y sont rangés dans des enveloppes fermées (chiffrées).
- Un **facteur** (le client LiveSync, sur le serveur) ouvre les enveloppes et recopie les pages dans un dossier.
- Claude passe par **une seule porte** (le MCP) pour lire ce dossier et y écrire.
- Des **photocopies** régulières (sauvegardes) permettent de retrouver une page perdue.

```
 iPhone --+                       SERVEUR (VPS)
 Mac 1  --+-- LiveSync --> [ CouchDB ] <--> [ client LiveSync ] <--> [ dossier .md ]
 Mac 2  --+    (HTTPS)     boîte aux          le facteur               |        |
                           lettres                                     |        |
                                                                       v        v
 Claude <------------------------- HTTPS ------------------------- [ MCP ]   sauvegardes
                                                                       |
                                                                       v
                                                                 intervals.icu
```

## Flux 1 : tu écris sur l'iPhone

```
 Tu tapes une note dans Obsidian
          |
          v
 Fichier enregistré sur l'iPhone ....... marche sans réseau
          |
          |  Obsidian ouvert + réseau
          v
 LiveSync chiffre et envoie ----------> CouchDB
                                          |
                                          v
                               le client du serveur déchiffre
                                          |
                                          v
                               fichier .md dans le dossier
```

Sur iPhone, la synchro ne tourne que quand Obsidian est ouvert.

## Flux 2 : Claude lit

```
 « coach, check ma séance »
          |
          v
 Claude -> get_coach_guide        (les consignes du coach)
        -> read_note _profil.md, _programme.md
        -> list_notes / read_note (la note du jour)
        -> list_activities        (intervals.icu)
          |
          v
 Retour court, avec ton ressenti
```

Claude ne voit que les fichiers `.md` et `.csv`. Il voit le dossier du serveur : une note pas encore synchronisée lui est invisible.

## Flux 3 : Claude écrit

Claude n'écrit que si tu l'as demandé ou accepté.

```
 read_note  -> contenu + version (une empreinte du contenu)
     |
     v
 edit_note(passage à remplacer, nouveau texte, version)
     |
     +-- version identique ? oui -> écriture d'un coup (jamais de note à moitié)
     |                                   |
     |                                   v
     |                     client LiveSync -> CouchDB -> iPhone et Mac
     |
     +-- non (la note a changé) -> REFUS -> relire la note, recommencer
```

`create_note` crée une nouvelle note et refuse si elle existe déjà. Il n'y a aucun outil pour supprimer ou renommer.

## Flux 4 : les sauvegardes

```
 Avant la migration : ancien carnet --> copie hors iCloud --> GitHub privé

 Toutes les heures  : dossier du serveur --(s'il y a un changement)--> GitHub privé
 Chaque nuit        : dossier du serveur --> restic (chiffré)
 Pendant 30 jours   : l'ancien carnet iCloud reste intact
```

CouchDB n'est pas sauvegardée : on la reconstruit à partir des fichiers.

Le script horaire `deploy/carnet/backup-carnet.sh` a des protections :

- s'il n'y a plus aucune note `.md`, il n'enregistre rien ;
- si plus de 10 fichiers et plus de 10 % ont disparu, la branche `main` ne bouge pas : l'état est mis sur une branche `alerte-suppressions-...`. Pour valider : `ACCEPT_DELETIONS=1` ;
- il ne force jamais un envoi ;
- `backup-carnet.sh check` échoue si la dernière réussite date de plus de 3 heures.

`deploy/carnet/carnet-hourly.sh` est lancé par cron à la minute 17. Il relance d'abord le client LiveSync s'il est arrêté ou en panne, puis fait la sauvegarde. La sauvegarde de nuit contrôle aussi que la sauvegarde horaire est récente. Restaurations testées depuis GitHub, l'archive locale et restic.

## Fichiers concernés

| Fichier | Rôle | État |
|---|---|---|
| `carnet.py` | Accès sûr au dossier : chemins, lecture, recherche, écriture atomique | Écrit |
| `server.py` | Déclare les outils MCP et `get_coach_guide` | Écrit |
| `tests/test_carnet.py`, `tests/test_server.py` | Tests automatiques | Passent |
| `deploy/carnet/docker-compose.yml` | CouchDB et client LiveSync | En production |
| `deploy/carnet/setup.sh` | Dossiers, secrets, compte de synchro, adresses de configuration | En production |
| `deploy/docker-compose.prod.yml`, `deploy/Dockerfile` | Embarquent `carnet.py` et les consignes, montent le dossier | En production |
| `scripts/deploy-prod.sh` | Envoie aussi `carnet.py` et les `SKILL.md` commités du repo `coach` | Utilisé |
| `scripts/compare-carnet.py` | Compare deux dossiers fichier par fichier | Écrit |
| `deploy/carnet/backup-carnet.sh` | Sauvegarde horaire vers GitHub | En production |
| `deploy/carnet/carnet-hourly.sh` | Relance LiveSync si besoin, puis sauvegarde | En production |
| `http/carnet-livesync.http` | Requêtes de test manuel | Écrit |
| Skills du repo `coach` | Carnet local ou connecteur, intervals.icu en premier pour le cardio | Modifiés, à tester sur iPhone |

## En cas de panne

| Panne | Ce qui se passe | Quoi faire |
|---|---|---|
| Pas de réseau sur l'iPhone | Tu écris quand même, l'envoi attend | Rouvrir Obsidian avec du réseau |
| Obsidian fermé sur l'iPhone | Rien ne part, rien n'arrive | L'ouvrir avant de parler au coach |
| CouchDB arrêtée | Les appareils gardent leurs copies, plus d'échange. Claude voit une copie en retard | Redémarrer le service |
| Client LiveSync arrêté | Le dossier du serveur ne bouge plus. Les appareils se synchronisent encore entre eux | Regarder ses logs |
| Beaucoup de fichiers disparus au démarrage | Le client s'arrête exprès | Comprendre pourquoi. Ne jamais forcer |
| MCP arrêté | Claude n'a plus accès au carnet ni aux stats par ce serveur | Saisie à la main dans Obsidian |
| intervals.icu indisponible | Pas de stats automatiques | Donner un export (FIT, GPX, CSV), une capture ou le texte |
| Conflit entre deux appareils | Aucune version ne doit être écrasée (à vérifier). La copie du serveur peut être en retard | Trancher dans Obsidian |
| Note effacée par erreur | La suppression se propage aux appareils | Reprendre la note dans Git ou restic |
| Serveur perdu | Les appareils ont toujours leurs copies | Reconstruire, puis renvoyer les fichiers |

Risque accepté : quelqu'un qui prend le contrôle du serveur peut lire le carnet.
