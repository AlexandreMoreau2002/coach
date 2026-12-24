# Guide de test manuel du carnet synchronisé

État au 2026-12-24 : ces scénarios n'ont pas encore été joués. Les libellés des menus Obsidian et LiveSync sont à vérifier.

## Règles de sécurité

- Le vrai carnet iCloud n'est **jamais supprimé** pendant les tests.
- Le vrai carnet iCloud n'est **jamais ouvert avec le plugin LiveSync**.
- On teste dans un **nouveau coffre vide, hors iCloud**, sur une base de test.
- Tu saisis toi-même les mots de passe et phrases secrètes. Ne les colle ni dans une conversation, ni dans ce repo.
- Dans le plugin, ne jamais choisir une option qui reconstruit ou écrase la base distante sans savoir pourquoi.

## Prérequis

- [ ] Une sauvegarde du carnet existe et une restauration a été vérifiée.
- [ ] CouchDB et le client LiveSync tournent, en HTTPS (par exemple `https://couch.example.com`).
- [ ] Une base de test a été créée avec `deploy/carnet/setup.sh base NOM CONTENEUR HOTE`.
- [ ] Le client du serveur et le MCP pointent sur le **coffre de test**, pas sur le vrai carnet.
- [ ] Tu as récupéré l'adresse de configuration des appareils et sa phrase secrète, rangées dans ton gestionnaire de mots de passe.
- [ ] Le connecteur « Intervals » de l'app Claude utilise la nouvelle URL.

### Préparer les appareils

1. iPhone : créer un coffre `carnet-test`, **sans iCloud**.
2. Mac : créer un dossier vide `~/Obsidian/carnet-test` (pas dans Bureau ni Documents), puis l'ouvrir comme coffre.
3. Sur chacun : installer le plugin « Self-hosted LiveSync », utiliser l'adresse de configuration et saisir toi-même sa phrase secrète.
4. Indiquer que l'on rejoint une base existante.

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

### 6. intervals indisponible et export manuel

1. Choisir une sortie qui n'est pas encore dans intervals (montre non synchronisée), ou dire à Claude de faire comme si intervals était indisponible.
2. Lui donner un export FIT, GPX, CSV, une capture ou les stats tapées, avec ton ressenti.
3. Demander le bilan.

Attendu : Claude utilise ce que tu donnes, n'invente aucune donnée absente, et n'écrit dans la note qu'après ton accord.

### 7. Restauration depuis Git

À faire quand la sauvegarde horaire est en place (à vérifier).

1. Attendre ou lancer une sauvegarde, puis noter l'heure.
2. Cloner le repo privé dans un **dossier neuf et vide**, hors iCloud et hors coffre.
3. Copier le dossier du coffre de test à côté, puis comparer :

```bash
python3 scripts/compare-carnet.py DOSSIER_REFERENCE DOSSIER_CLONE
```

Attendu : `IDENTIQUES : N fichiers`.

Sur le serveur, `backup-carnet.sh check` doit aussi réussir.

4. Pour une note effacée exprès dans le coffre de test : la retrouver dans l'historique Git et la recopier.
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
- [ ] Requêtes de `http/carnet-livesync.http` conformes, mauvais secret en 404
- [ ] Les logs d'accès n'enregistrent pas le chemin secret
- [ ] Le vrai carnet iCloud est intact
- [ ] Aucun secret dans le repo ni dans une conversation

**On ne passe au vrai carnet que si tout est coché.** La bascule se fait par copie, l'ancien coffre reste intact au moins 30 jours.
