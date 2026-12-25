# Guide de test manuel du carnet synchronisé

Pour suivre une note du connecteur « Coach » à Obsidian, voir [le fonctionnement du coach](../../../docs/fonctionnement-systeme.md). Le serveur a été testé avec un appareil simulé. Sur un appareil déjà configuré, passe directement aux scénarios.

## Démarrage rapide : brancher un appareil

1. Sur le Mac, copier l'adresse de configuration (valable 7 jours) puis la coller sur l'appareil :

```bash
ssh vps-ovh-projets sudo cat /etc/dokploy/secrets/carnet-carnet/uri-appareils | pbcopy
```

2. Dans Obsidian, créer un **nouveau coffre vide**, sans iCloud, puis installer et activer « Self-hosted LiveSync ».
3. Toucher la notification `Welcome to Self-hosted LiveSync`.
4. Choisir `I am adding a device to an existing synchronisation setup`. **Jamais** `I am setting this up for the first time` : ce choix peut écraser le serveur.
5. Choisir `Use a Setup URI (Recommended)`, coller l'adresse, puis la phrase secrète :

```bash
ssh vps-ovh-projets sudo cat /etc/dokploy/secrets/carnet-carnet/uri-passphrase | pbcopy
```

6. `Test Settings and Continue`, puis `Restart and Fetch Data`, puis `Overwrite all with remote files` (le coffre est vide).
7. Dans les réglages du plugin, `Sync Settings`, `Synchronization Method`, `Sync Mode` : choisir `LiveSync`. Sans cela, l'appareil ne se synchronise pas tout seul.

Mac du travail (branchement et nettoyage de l'ancien coffre) : suivre [mac-travail.md](mac-travail.md).

Adresse expirée : relancer `carnet-setup.sh base carnet CONTENEUR_COUCHDB HOTE` sur le serveur, les clés restent les mêmes.

## Règles de sécurité

- Si l'ancien coffre iCloud existe encore, garde-le intact pendant les tests.
- Active LiveSync uniquement dans le nouveau coffre `carnet`.
- On teste dans un **nouveau coffre vide, hors iCloud**. Le serveur contient une copie du carnet.
- Tant qu'un appareil utilise encore le coffre iCloud, ce qu'il y écrit n'arrive pas sur le serveur : n'écrire que d'un côté.
- Tu saisis toi-même les mots de passe et phrases secrètes. Ne les colle ni dans une conversation, ni dans ce repo.
- Dans le plugin, ne jamais choisir une option qui reconstruit ou écrase la base distante sans savoir pourquoi.

## Prérequis

- [ ] Une sauvegarde du carnet existe et une restauration a été vérifiée.
- [ ] CouchDB et le client LiveSync tournent, en HTTPS (par exemple `https://couch.example.com`).
- [ ] Tu as récupéré l'adresse de configuration des appareils et sa phrase secrète, rangées dans ton gestionnaire de mots de passe.
- [ ] Le connecteur « Coach » de l'app Claude utilise la même adresse privée que Codex.

### Préparer les appareils

1. iPhone : nouveau coffre `carnet`, **sans iCloud**.
2. Mac : nouveau coffre `carnet` dans `~/Obsidian` (pas dans Bureau ni Documents).
3. Sur chacun, suivre le démarrage rapide ci-dessus. Supprimer les notes d'essai à la fin.

## Scénarios

### 1. Note créée sur l'iPhone, lue par Claude

1. Sur iPhone, créer `essai-iphone.md` avec le texte `bonjour depuis le téléphone`.
2. Garder Obsidian ouvert jusqu'à la fin de la synchro.
3. Dans Claude, demander : « lis la note essai-iphone ».

Attendu : Claude affiche le même texte.

### 2. Claude écrit, l'iPhone voit

1. Demander à Claude : « ajoute la ligne "vu par Claude" à essai-iphone ».
2. Vérifier qu'il lit la note avant de la modifier.
3. Ouvrir Obsidian sur iPhone, puis sur le Mac.

Attendu : la ligne apparaît une seule fois sur les deux appareils.

Variante : demander à Claude de créer `essai-claude.md`. La note doit arriver sur l'iPhone.

### 3. Modification hors ligne

1. Mettre l'iPhone en mode avion.
2. Modifier `essai-iphone.md` et créer `hors-ligne.md`.
3. Avant de rétablir le réseau, demander à Claude de lire `hors-ligne.md`. Attendu : introuvable.
4. Rétablir le réseau et rouvrir Obsidian.

Attendu : les deux changements arrivent sur le serveur et sur le Mac.

### 4. Accents et apostrophes

1. Sur Mac, créer le dossier `Décembre` et la note `séance d'épaules à côté.md`.
2. La lire avec Claude, puis la lui faire modifier.
3. Vérifier sur l'iPhone.

Attendu : une seule note et un seul dossier, aucun doublon.

### 5. Conflit

**A. Entre deux appareils**

1. Synchroniser `conflit.md` contenant `ligne de départ` sur l'iPhone et le Mac.
2. Couper le réseau des deux.
3. Remplacer la ligne par `version iPhone` sur l'un et `version Mac` sur l'autre.
4. Rétablir le réseau, ouvrir Obsidian des deux côtés.

Attendu : un conflit à trancher ou les deux textes présents. **Les deux versions doivent rester récupérables.** Sinon, arrêter là.

**B. Entre Claude et toi**

1. Demander à Claude de lire `conflit.md`.
2. La modifier sur l'iPhone et attendre la synchro.
3. Demander à Claude de modifier la note sans la relire.

Attendu : refus, puis relecture. Ta modification n'est pas écrasée.

### 6. intervals.icu indisponible et export manuel

1. Choisir une sortie qui n'est pas encore dans intervals.icu (montre non synchronisée), ou dire à Claude de faire comme si intervals.icu était indisponible.
2. Lui donner un export FIT, GPX, CSV, une capture ou les stats tapées, avec ton ressenti.
3. Demander le bilan.

Attendu : Claude utilise ce que tu donnes, n'invente aucune donnée absente, et n'écrit dans la note qu'après ton accord.

### 7. Restauration depuis Git

La sauvegarde tourne chaque heure (minute 17).

1. Attendre ou lancer une sauvegarde, puis noter l'heure.
2. Cloner le repo privé dans un **dossier neuf et vide**, hors iCloud et hors coffre.
3. Copier le dossier du coffre à côté, puis comparer depuis la racine du dépôt `coach` :

```bash
python3 mcp/scripts/compare-carnet.py DOSSIER_REFERENCE DOSSIER_CLONE
```

Attendu : `IDENTIQUES : N fichiers`.

Sur le serveur, `backup-carnet.sh check` doit aussi réussir.

4. Pour une note effacée exprès dans le coffre : la retrouver dans l'historique Git et la recopier.
5. Refaire la comparaison avec une restauration restic, dans un autre dossier neuf.

### 8. Test complet depuis l'iPhone

Dire « coach, check ma séance » dans Claude.

Attendu : consignes, profil, programme, note du jour et dernière activité sont chargés. Si le mot « coach » ne suffit pas, créer un projet Claude dont l'instruction demande d'utiliser le connecteur.

## Cas limites

| Essai | Attendu |
|---|---|
| Créer une note qui existe déjà | Refus, rien n'est écrasé |
| Créer `essai.md` quand `Essai.md` existe | Refus (différence de casse) |
| Chemin avec `..`, absolu, ou dossier caché | Refus |
| Lire une image ou un `.txt` | Refus, seuls `.md` et `.csv` |
| Note de plus de 1 Mo | Refus |
| Passage absent ou présent deux fois dans `edit_note` | Refus avec une explication |
| Demander à Claude de supprimer une note | Impossible, il le dit |
| Redémarrer le client du serveur | Aucun doublon, aucune perte |
| Retirer beaucoup de fichiers du dossier de test du serveur | Le client refuse de démarrer |
| Lancer la sauvegarde après plus de 10 suppressions (et plus de 10 %) | `main` inchangée, branche `alerte-suppressions-...` |

## Checklist finale

- [ ] Scénarios 1 à 8 réussis
- [ ] Aucune version perdue dans le scénario 5
- [ ] Aucun doublon avec les accents
- [ ] Restauration identique depuis GitHub seul, puis depuis restic seul
- [ ] Requêtes de `mcp/http/carnet-livesync.http` conformes, mauvais secret en 404
- [ ] Les logs d'accès n'enregistrent pas le chemin secret
- [ ] Les notes de l’ancien coffre ont été comparées si celui-ci est encore disponible
- [ ] Aucun secret dans le repo ni dans une conversation

Si l'ancien coffre iCloud est encore présent, compare les deux copies avant de le retirer. Suis [les étapes de vérification](mac-travail.md#5-comparer-avec-lancien-coffre).
