# Carnet d'entraînement accessible partout : design

Date : 2026-12-24. Statut : à relire par Alexandre.

Ce repo est public : ni secret, ni URL réelle, ni identifiant Dokploy, ni contenu du carnet ici.

## Objectif

- Remplir le carnet dans Obsidian sur l'iPhone et les 2 Mac, même hors ligne.
- Dire « coach, check ma séance » dans Claude sur le téléphone, avec son ressenti : Claude lit le carnet et les stats intervals.icu, puis écrit dans le carnet.
- Ne jamais perdre de données. Priorité sur tout le reste.

Hors périmètre : les autres coffres Obsidian, la suppression ou le renommage de notes par Claude, le bilan automatique programmé.

## Architecture

```
iPhone ─┐                    VPS
Mac 1  ─┼─ plugin LiveSync ──► CouchDB ◄──► client LiveSync ◄──► dossier du carnet (.md)
Mac 2  ─┘      (HTTPS)                                             │            │
                                                                   ▼            ▼
                                        Claude ◄── HTTPS ──────── MCP     sauvegardes
                                                                   │      (GitHub privé, restic)
                                                                   ▼
                                                             intervals.icu
```

| Élément | Rôle | Choix |
|---|---|---|
| CouchDB | Point de rencontre des appareils | Nouveau compose Dokploy `carnet`, HTTPS, compte dédié, limite 256 Mo |
| Client LiveSync | Transforme la base en vrais fichiers et inversement | Image officielle `livesync-cli`, mode `daemon`, version figée, limite 256 Mo |
| Dossier du carnet | Copie lisible par le MCP et les sauvegardes | Dossier de l'hôte, hors de la release |
| MCP | Seule porte de Claude vers le carnet | Le serveur existant, avec le dossier monté |

Le VPS a environ 1,1 Go de mémoire disponible et 14 Go de disque (mesuré le 2026-12-24). Les limites évitent de gêner les autres projets.

## Synchronisation

- LiveSync chiffre le contenu envoyé à CouchDB. Le VPS possède la phrase secrète, puisqu'il doit écrire les fichiers en clair pour Claude.
- Sur iPhone, la synchro ne tourne que quand Obsidian est ouvert.
- Un conflit de synchro n'est jamais résolu en écrasant une version : il est tranché dans Obsidian. D'ici là, la copie du VPS peut être en retard sur cette note.
- Le client LiveSync s'arrête s'il manque beaucoup de fichiers au démarrage. On garde cette protection, sans jamais utiliser l'option qui la contourne automatiquement.

Sur les Mac, le carnet va dans `~/Obsidian/carnet d'entrainement`. Il ne va ni dans Bureau ni dans Documents, qu'iCloud peut synchroniser. Sur l'iPhone, le coffre est créé en local, sans iCloud.

## Outils MCP ajoutés

| Outil | Comportement |
|---|---|
| `list_notes(folder)` | Liste les notes et leur date de modification |
| `read_note(path)` | Contenu et empreinte de la version lue |
| `search_notes(query)` | Recherche de texte |
| `create_note(path, content)` | Refuse si la note existe déjà |
| `edit_note(path, old_text, new_text, version)` | Remplace un passage unique, refuse si la note a changé depuis la lecture |
| `get_coach_guide(topic)` | Consignes du coach : coach, cardio, seance, methodes, nutrition, analyse-seances, recherche |

- Aucun outil de suppression.
- Seuls les `.md` et `.csv` du carnet sont accessibles. Les chemins absolus, `..`, liens symboliques sortants et dossiers cachés sont refusés.
- L'écriture passe par un fichier temporaire caché, puis un renommage, pour ne jamais laisser une note à moitié écrite.
- Les instructions du serveur disent : si Alexandre dit « coach » ou parle de sa séance, appeler `get_coach_guide`, puis lire `_profil.md` et `_programme.md`.

## Skills du coach

Le repo `coach` reste la seule source des consignes. Le script de déploiement en copie les `SKILL.md` dans la release.

Changements dans ce repo :
- utiliser le connecteur quand le carnet local est absent, le dossier local sinon ;
- remplacer les chemins iCloud par le nouveau dossier ;
- `cardio` lit d'abord intervals.icu. Les exports manuels FIT, GPX, CSV, capture ou texte restent acceptés en secours.

## Sauvegardes

1. Avant toute migration : archive locale datée, puis premier envoi dans un repo GitHub **privé** dédié.
2. Ensuite, toutes les heures sur le VPS : commit s'il y a un changement, puis push. Clé de déploiement limitée à ce repo, jamais de push forcé. Les données Git sont hors du dossier synchronisé.
3. Chaque nuit : le dossier du carnet rejoint la sauvegarde restic chiffrée existante.
4. Une sauvegarde en échec déclenche l'alerte par e-mail déjà en place.
5. L'ancien carnet iCloud reste intact au moins 30 jours, renommé pour ne plus être utilisé. Alexandre décide seul de le supprimer.

CouchDB n'est pas sauvegardée : elle se reconstruit depuis les fichiers.

## Sécurité

- CouchDB : HTTPS uniquement, aucun accès anonyme, compte de synchro distinct de l'administrateur.
- MCP : secret long dans l'URL. Il est régénéré au déploiement, car l'actuel est apparu dans une conversation et donnera désormais accès en écriture. Vérifier que les logs d'accès n'enregistrent pas ce chemin.
- Secrets dans des fichiers root 600 sur le VPS. Alexandre saisit lui-même mots de passe et phrases secrètes sur ses appareils, et les garde dans son gestionnaire de mots de passe.
- Risque accepté : quelqu'un qui prendrait le contrôle du VPS lirait le carnet.

## Mise en place, avec un arrêt possible à chaque étape

1. Sauvegarde du carnet et vérification d'une restauration.
2. CouchDB et client LiveSync, avec un coffre de test.
3. Test sur l'iPhone et un Mac. **On ne continue que si tout passe.**
4. Outils MCP et consignes du coach, testés sur le coffre de test.
5. Bascule du vrai carnet : un Mac, puis l'iPhone, puis le second Mac, en comparant le nombre et le contenu des fichiers.
6. Mise à jour des skills, de la doc VPS et des pages Notion.

Retour arrière jusqu'à la fin de l'étape 5 : rouvrir le coffre iCloud, resté intact.

## Critères de réussite

- Une note écrite hors ligne sur l'iPhone arrive sur le VPS et les Mac après réouverture d'Obsidian avec du réseau.
- Une note créée par Claude apparaît sur l'iPhone.
- Une même note modifiée hors ligne à deux endroits ne perd aucune des deux versions.
- Les noms avec accents et apostrophes passent sans doublon.
- `edit_note` refuse une version périmée, et tout chemin hors du carnet est refusé (tests automatisés).
- Le carnet se restaure depuis GitHub seul, puis depuis restic seul, à l'identique.
- Depuis l'app Claude de l'iPhone, « coach, check ma séance » charge les consignes, le carnet et la dernière activité.

## Inconnues

- ChatGPT : l'usage d'un MCP perso sur iPhone et avec une offre personnelle n'est pas confirmé. Testé à la fin, non bloquant.
- Claude mobile : le déclenchement par le seul mot « coach » est à vérifier. Secours : un projet Claude dont l'instruction demande d'utiliser le connecteur.
