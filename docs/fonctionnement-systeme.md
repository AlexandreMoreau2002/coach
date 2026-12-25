# Mon système coach : comment tout fonctionne

État vérifié le 25 décembre 2026. Ce dépôt est public : ce document ne contient ni adresse du serveur, ni secret, ni donnée d'entraînement. Les exemples sont inventés.

**Pressé ?** Lis les parties 1 et 2, puis garde la partie 10 (« En cas de panne ») sous la main.

1. [Le système en une minute](#1-le-système-en-une-minute)
2. [Au quotidien](#2-au-quotidien)
3. [Où sont mes données](#3-où-sont-mes-données)
4. [La synchro du carnet](#4-la-synchro-du-carnet)
5. [Le connecteur](#5-le-connecteur)
6. [Claude et Codex](#6-claude-et-codex)
7. [Les skills](#7-les-skills)
8. [Versionning et sauvegardes](#8-versionning-et-sauvegardes)
9. [Exemples concrets](#9-exemples-concrets)
10. [En cas de panne](#10-en-cas-de-panne)
11. [Sécurité](#11-sécurité)
12. [Ce qui reste à faire](#12-ce-qui-reste-à-faire)
13. [Glossaire](#13-glossaire)

---

## 1. Le système en une minute

Il y a quatre choses à retenir :

| Brique | Image | Rôle |
|---|---|---|
| **Le carnet** (Obsidian) | Un cahier | Tes séances, ton programme, ton profil |
| **La montre** (Garmin, puis intervals.icu) | Un chronomètre | Tes stats : allure, fréquence cardiaque, sommeil |
| **Les skills** (ce dépôt) | Un mode d'emploi | Comment le coach doit réfléchir et écrire |
| **Le connecteur** (sur ton serveur) | Un guichet | Donne les trois à Claude et à Codex |

```mermaid
flowchart LR
    subgraph appareils["Tes appareils"]
        iphone["iPhone<br/>Obsidian"]
        mac["Mac<br/>Obsidian"]
    end
    subgraph stats["Tes stats"]
        montre["Montre Garmin"] --> garmin["Garmin Connect"] --> intervals["intervals.icu"]
    end
    subgraph serveur["Ton serveur"]
        sync["Synchro<br/>LiveSync"] <--> notes["Carnet<br/>fichiers .md"]
        notes <--> connecteur["Connecteur<br/>MCP"]
        guides["Copie des skills"] --> connecteur
    end
    subgraph ia["Ton coach"]
        claude["Claude"]
        codex["Codex"]
    end
    iphone <--> sync
    mac <--> sync
    intervals --> connecteur
    connecteur <--> claude
    connecteur <--> codex
    notes --> github["Sauvegardes"]
```

Claude et Codex ne stockent pas ton carnet : ils viennent le lire au guichet quand tu leur parles.

---

## 2. Au quotidien

| Tu veux | Tu fais |
|---|---|
| Préparer une séance | Dis « coach » et réponds aux 3 questions |
| Remplir ta séance | Écris dans Obsidian, même sans réseau |
| Faire le bilan | Ouvre Obsidian quelques secondes, puis dis « coach, check ma séance » avec ton ressenti |
| Voir ce que Claude a écrit | Ouvre Obsidian, la note arrive |

**Trois réflexes :**

1. **Sur iPhone, ouvre Obsidian avant de parler au coach.** La synchro ne tourne que quand l'app est ouverte.
2. **Écris uniquement dans le coffre `carnet`**, jamais dans l'ancien coffre iCloud.
3. **Ne vide jamais le coffre** pour « repartir de zéro » : la suppression partirait sur tous tes appareils.

---

## 3. Où sont mes données

| Donnée | Où elle vit | Qui peut la lire |
|---|---|---|
| Notes du carnet | Une copie complète sur chaque appareil, une sur le serveur | Toi, et Claude ou Codex par le connecteur |
| Notes en transit | Base CouchDB du serveur, chiffrées | Personne sans la phrase secrète |
| Stats de sport et sommeil | Garmin Connect, puis intervals.icu | Toi, et le connecteur (lecture seule) |
| Skills | Ce dépôt, public sur GitHub | Tout le monde : jamais de donnée perso ici |
| Sauvegardes du carnet | Dépôt GitHub privé et sauvegarde chiffrée hors du serveur | Toi |
| Notes médicales | `Coffre obsidian/santé`, dans iCloud | Toi. **Le connecteur n'y a pas accès** |

Les emplacements utiles :

```text
Sur le Mac
  ~/Obsidian/carnet/              ton carnet, dans Obsidian
  ~/claude-plugins/coach/         les skills (ce dépôt)
  ~/Desktop/dev/intervals-mcp/    le code du connecteur
  ~/.codex/skills/                les petits skills de Codex
  ~/.config/coach-mcp/            le lanceur de Codex et l'adresse secrète

Sur le serveur
  /srv/carnet/vault/              le carnet lu par le connecteur
  /srv/carnet/git/                l'historique, avant envoi sur GitHub
```

Le carnet n'est **plus dans iCloud**. L'ancien coffre a été mis à la corbeille d'iCloud Drive le 25 décembre 2026.

---

## 4. La synchro du carnet

L'outil est **Self-hosted LiveSync**, un plugin Obsidian gratuit. Ton serveur sert de point de rendez-vous.

```mermaid
sequenceDiagram
    participant T as iPhone
    participant B as Serveur : CouchDB
    participant F as Serveur : client LiveSync
    participant D as Serveur : dossier .md
    participant M as Mac
    T->>T: tu écris, la note est gardée sur l'iPhone
    T->>B: envoi chiffré, Obsidian ouvert
    B->>M: la note arrive sur le Mac
    B->>F: même changement
    F->>D: déchiffre et écrit le fichier .md
    Note over D: Claude et Codex lisent ici
```

- **CouchDB** est la boîte aux lettres : elle reçoit et redistribue des paquets chiffrés.
- **Le client LiveSync** est le facteur : il ouvre les paquets et en fait de vrais fichiers `.md`.
- Le chemin marche dans l'autre sens : une note écrite par Claude part vers tes appareils.
- En test, un changement passe en 1 seconde environ quand tout est ouvert.
- Les réglages d'Obsidian (thème, plugins) ne sont pas synchronisés, seulement les notes.

**Deux modifications en même temps ?** Évite de modifier la même note à deux endroits avant qu'elle soit synchronisée. En cas de conflit, c'est dans Obsidian que tu tranches.

---

## 5. Le connecteur

Le connecteur (« intervals » dans Claude) est un petit programme sur ton serveur, allumé en permanence, même quand ton Mac est éteint. Il suit un standard appelé **MCP**, que Claude et Codex comprennent tous les deux.

| Outil | Ce qu'il fait |
|---|---|
| `get_training_context` | Profil, programme, séances récentes et prévues, stats : tout en un appel |
| `get_coach_guide` | Le mode d'emploi du coach (la copie des skills) |
| `list_activities`, `get_activity` | Tes sorties et leur détail |
| `get_activity_streams` | La fréquence cardiaque et l'allure au fil de la sortie |
| `get_wellness` | Forme, fatigue, sommeil, fréquence cardiaque de repos |
| `list_notes`, `read_note`, `search_notes` | Trouver et lire tes notes |
| `create_note`, `edit_note` | Créer ou modifier une note |

**Ce qu'il ne peut pas faire :** supprimer, déplacer ou renommer une note, sortir du dossier du carnet, modifier tes données Garmin.

### Pourquoi il ne peut pas écraser ton texte

Chaque lecture donne un numéro de version, une sorte d'empreinte de la note. Pour modifier, il faut rendre ce numéro.

```mermaid
flowchart TD
    A["Claude lit la note<br/>et reçoit sa version"] --> B["Claude propose un texte"]
    B --> C{"Tu es d'accord ?"}
    C -- non --> Z["Rien n'est écrit"]
    C -- oui --> D{"La note a changé<br/>depuis la lecture ?"}
    D -- non --> E["Modification enregistrée<br/>puis synchronisée"]
    D -- oui --> F["Refus : ton texte est gardé"]
    F --> A
```

Le contrôle de version est imposé par le serveur. Demander ton accord est une consigne donnée au coach : tu peux donc aussi régler Claude pour confirmer chaque écriture.

---

## 6. Claude et Codex

Tous arrivent au même carnet, mais pas par le même chemin.

```mermaid
flowchart TD
    subgraph partout["Partout"]
        app["Claude<br/>iPhone, web, app Mac"]
    end
    subgraph surmac["Sur ton Mac"]
        cc["Claude Code"]
        cx["Codex"]
    end
    app --> mcp["Connecteur<br/>sur le serveur"]
    cx --> lanceur["Lanceur local<br/>lit l'adresse secrète"] --> mcp
    cc --> plugin["Plugin coach<br/>ce dépôt"]
    plugin --> local["Carnet local<br/>~/Obsidian/carnet"]
    cc -. "stats, et carnet en secours" .-> mcp
    mcp <--> carnet["Carnet du serveur"]
    local <-. "LiveSync" .-> carnet
```

| | Claude (iPhone, web) | Claude Code (Mac) | Codex (Mac) |
|---|---|---|---|
| **Comment l'appeler** | « coach » | `/coach` ou « coach » | « coach » |
| **D'où viennent les consignes** | Copie des skills sur le serveur | Fichiers de ce dépôt | Petits skills locaux, qui renvoient vers le serveur |
| **Accès au carnet** | Connecteur | Dossier local, sinon connecteur | Connecteur, dossier local en secours |
| **Accès aux stats** | Connecteur | Connecteur | Connecteur |
| **Marche si le Mac est éteint** | Oui | Non | Non |

**Claude Code** lit directement ce dossier : un skill modifié ici est pris en compte à la session suivante, sans réinstallation. Attention, son accès local au carnet (`obsidian-carnet`, déclaré dans `.mcp.json`) sait, lui, supprimer et déplacer des notes.

**Codex** a ses propres fichiers dans `~/.codex/skills/` (`coach`, `seance`, `analyse-seances`, `recherche`, `coach-entrainement`). Ils sont courts et disent surtout : « demande les consignes au connecteur ». Pas besoin de recopier tes skills dedans. Son lanceur garde l'adresse secrète hors de `config.toml`, qui est versionné.

**ChatGPT sur téléphone** n'est pas branché et n'a pas été testé.

---

## 7. Les skills

Un skill est un fichier texte, `skills/<nom>/SKILL.md`, qui explique au coach comment faire une tâche.

| Skill | Quand il sert |
|---|---|
| `coach` | Point d'entrée : pose les 3 questions et choisit la suite |
| `seance` | Écrit une séance au bon format dans le carnet |
| `analyse-seances` | Résume tes dernières séances, tes records, tes tendances |
| `cardio` | Analyse une course, un trail ou une marche |
| `methodes` | Référentiel : séries, charges, progression |
| `nutrition` | Suit les repas et les macros |
| `recherche` | Vérifie une question dans les études |

```mermaid
flowchart TD
    dire["Tu dis « coach »"] --> quoi{"Tu arrives avec<br/>une séance terminée ?"}
    quoi -- oui --> bilan["Bilan direct"]
    bilan --> cardio["cardio, si c'est une sortie"]
    quoi -- non --> lire["Lit profil, programme<br/>et analyse-seances"]
    lire --> check["3 questions :<br/>forme, douleurs, temps"]
    check --> creer["Créer une séance"] --> seance["seance + methodes"]
    check --> theme["Réfléchir à un thème"] --> rech["methodes + recherche"]
    check --> plan["Revoir le programme"] --> prog["_programme.md"]
```

### Le piège : un skill existe à deux endroits

```mermaid
flowchart LR
    edit["Tu modifies<br/>skills/.../SKILL.md"] --> cc["Claude Code sur ce Mac<br/>à jour à la prochaine session"]
    edit --> commit["git commit"] --> deploy["scripts/deploy-prod.sh<br/>dans intervals-mcp"]
    deploy --> srv["Copie du serveur"]
    srv --> tel["Claude iPhone et web, Codex<br/>à jour"]
```

Tant que tu n'as pas commité **et** redéployé, ton iPhone et Codex utilisent l'ancienne version. Pousser sur GitHub ne suffit pas. Le script refuse de partir si un skill n'est pas commité.

```bash
cd ~/Desktop/dev/intervals-mcp && scripts/deploy-prod.sh
```

---

## 8. Versionning et sauvegardes

**Versionner**, c'est garder chaque ancienne version. **Synchroniser**, c'est avoir la même chose partout. La synchro ne protège pas d'une erreur : elle la recopie. C'est l'historique qui te sauve.

### Quatre dépôts, quatre rôles

| Dépôt GitHub | Contenu | Visibilité | Qui enregistre |
|---|---|---|---|
| `coach` | Skills, plugin, cette doc | Public | Toi ou Claude, à la main |
| `intervals-mcp` | Code du connecteur et de la synchro | Public | Toi ou Claude, à la main |
| `carnet-entrainement` | Historique de tes notes | **Privé** | Le serveur, tout seul |
| `config` | Réglages de Claude et Codex, doc du serveur | **Privé** | Toi ou Claude, à la main |

Les skills de Codex (`~/.codex/skills/`) ne sont dans aucun de ces dépôts.

### Les sauvegardes du carnet

```mermaid
flowchart LR
    notes["Carnet<br/>sur le serveur"] -->|"chaque heure, à la minute 17"| test{"Beaucoup de notes<br/>ont disparu ?"}
    test -- non --> prive["GitHub privé<br/>branche main"]
    test -- oui --> alerte["Branche d'alerte<br/>main ne bouge pas"]
    notes -->|"chaque nuit, 3 h UTC"| nuit["Archive sur le serveur<br/>14 jours"]
    nuit --> hors["Copie chiffrée hors du serveur<br/>jusqu'à 6 mois"]
```

- **« Beaucoup »** veut dire plus de 10 fichiers et plus de 10 % du carnet.
- S'il ne reste aucune note, rien n'est enregistré.
- La sauvegarde horaire relance aussi la synchro si elle est arrêtée.
- Les restaurations depuis GitHub, l'archive et la copie chiffrée ont été testées.

**La limite :** une note créée puis effacée dans la même heure peut n'être dans aucune sauvegarde.

---

## 9. Exemples concrets

### Exemple 1 : le bilan d'une course

Tu rentres d'un footing de 8 km. Ta montre se synchronise et tu ouvres Obsidian.

> **Toi :** coach, check ma course. Jambes lourdes au début, bien ensuite.

```mermaid
sequenceDiagram
    actor Toi
    participant C as Claude
    participant K as Connecteur
    participant I as intervals.icu
    participant N as Carnet
    Toi->>C: check ma course + ressenti
    C->>K: contexte d'entraînement
    K->>N: profil, programme, séances
    K->>I: dernières sorties
    K-->>C: tout en une fois
    C->>K: détail de la sortie du jour
    K->>I: allure, fréquence cardiaque
    K-->>C: les chiffres
    C-->>Toi: retour court, et « je l'écris dans ta note ? »
    Toi->>C: oui
    C->>K: modifie la note, avec sa version
    K->>N: bilan ajouté
    Note over N: arrive sur tes appareils
```

Si la sortie n'apparaît pas, elle n'est pas encore arrivée sur intervals.icu : attends quelques minutes ou donne un export Garmin.

### Exemple 2 : une séance de muscu

1. Avant : « coach ». Tu réponds « en forme, rien à signaler, 1 h ».
2. Le coach crée `2026/Décembre/30.12.2026 - salle dos.md` avec des cases à cocher.
3. À la salle, tu ouvres Obsidian : la note arrive. Tu remplis tes charges, même sans réseau.
4. Après, tu rouvres Obsidian avec du réseau, puis « coach, check ma séance, dernière série trop lourde ».
5. Le coach lit **tes charges dans la note** (la montre ne les connaît pas) et te propose la suite.

### Exemple 3 : changer une règle du coach

Tu veux que le coach propose toujours un échauffement.

1. Modifie `skills/seance/SKILL.md`, ou demande-le à Claude Code.
2. Essaie sur le Mac dans une nouvelle session.
3. Commite, puis lance `scripts/deploy-prod.sh` dans `intervals-mcp`.
4. Ouvre une nouvelle conversation sur l'iPhone : la règle y est.

Pour une info **sur toi** (nouvel objectif, matériel), ne touche pas aux skills : modifie `_profil.md` ou `_programme.md` dans Obsidian. Pas de déploiement, c'est pris en compte dès la synchro.

### Exemple 4 : j'ai effacé une note

1. Ne panique pas, et ne vide rien d'autre.
2. Va sur GitHub, dépôt privé `carnet-entrainement`, et ouvre l'historique (« Commits »).
3. Ouvre une version d'avant l'erreur, retrouve la note, copie son texte.
4. Recrée la note dans Obsidian : elle repart sur tous tes appareils.

Si tu préfères, demande à Claude Code : « retrouve la note du 30 décembre dans le dépôt carnet-entrainement ».

---

## 10. En cas de panne

```mermaid
flowchart TD
    P["Le coach ne voit pas ce que j'attends"] --> Q{"Il manque quoi ?"}
    Q -- "une note" --> N1{"Obsidian est ouvert<br/>avec du réseau ?"}
    N1 -- non --> N2["Ouvre-le, attends un peu,<br/>redemande"]
    N1 -- oui --> N3["Vérifie que LiveSync<br/>est actif dans ce coffre"]
    Q -- "une sortie" --> S1{"Elle est dans<br/>Garmin Connect ?"}
    S1 -- non --> S2["Synchronise la montre"]
    S1 -- oui --> S3["Regarde sur intervals.icu,<br/>sinon donne un export"]
    Q -- "tout" --> T1["Connecteur coupé<br/>ou adresse changée"]
```

| Problème | Conséquence | Quoi faire |
|---|---|---|
| Pas de réseau | Tu écris quand même | Rouvrir Obsidian plus tard |
| Synchro en panne | Chaque appareil garde sa copie, plus rien ne circule | La relance est tentée chaque heure, sinon demander à Claude Code |
| Connecteur en panne | Plus de coach sur iPhone ni de stats | Claude Code lit encore le carnet local |
| intervals.icu en panne | Plus de stats automatiques | Donner un export FIT, GPX ou CSV, ou une capture |
| Serveur perdu | Plus de synchro ni de coach mobile | Tes notes restent sur tes appareils et dans les sauvegardes |
| Skill modifié sans effet sur iPhone | Ancienne version sur le serveur | Commiter et redéployer |

La phrase à donner à Claude Code : « le carnet ne se synchronise plus, lis `~/.claude/docs/vps-ovh.md` et regarde ce qui bloque ». Pour le détail technique, voir `docs/carnet-livesync/` dans `intervals-mcp`.

---

## 11. Sécurité

- **L'adresse du connecteur est une clé.** Qui la possède peut lire et modifier ton carnet et lire tes stats. Ne la colle ni dans une conversation, ni dans un dépôt, ni sur une capture d'écran.
- **Si elle fuite :** demande à Claude Code de changer le secret. Il faut ensuite mettre à jour l'adresse dans Claude **et** dans `~/.config/coach-mcp/` pour Codex.
- **L'adresse de configuration LiveSync et sa phrase secrète** ouvrent la synchro : garde-les dans ton gestionnaire de mots de passe.
- **Sur le serveur, les notes sont lisibles en clair.** C'est obligatoire pour que le coach les lise. Quelqu'un qui prendrait le contrôle du serveur pourrait donc les lire.
- **Ce que le coach lit passe par Anthropic ou OpenAI**, comme le reste de tes conversations.
- **Pas de note médicale dans le carnet**, elle deviendrait visible par le connecteur.

---

## 12. Ce qui reste à faire

| Élément | État au 25 décembre 2026 |
|---|---|
| Synchro du Mac perso | Vérifiée : fichiers identiques à ceux du serveur |
| Sauvegarde horaire | Vérifiée : passages automatiques réussis |
| Connecteur dans Claude | Vérifié depuis l'app Mac |
| Codex | Le lanceur répond et voit les 11 outils. « coach » dans une vraie conversation Codex : à essayer |
| iPhone | À confirmer par toi : synchro et « coach » dans l'app Claude |
| Mac du travail | Suivre `docs/carnet-livesync/mac-travail.md` dans `intervals-mcp`, **avant le 31 décembre 2026 au soir** (l'adresse de configuration expire) |
| Copie des skills sur le serveur | Un déploiement de retard : elle cite encore l'ancien dossier iCloud. Peu gênant, le connecteur dit d'ignorer les chemins locaux |

---

## 13. Glossaire

| Mot | En clair |
|---|---|
| **Coffre** (vault) | Un dossier de notes ouvert dans Obsidian |
| **Commit** | Une photo de tes fichiers à un instant donné |
| **CouchDB** | La base du serveur où passent les notes chiffrées |
| **Dépôt** (repo) | Un dossier dont Git garde l'historique |
| **Déployer** | Installer la nouvelle version sur le serveur |
| **LiveSync** | Le plugin Obsidian qui synchronise le carnet |
| **MCP** | Le standard qui permet à une IA d'utiliser des outils extérieurs |
| **Plugin** | Un paquet de skills et de réglages pour Claude Code |
| **Pousser** (push) | Envoyer ses commits sur GitHub |
| **Skill** | Un mode d'emploi que l'IA lit avant d'agir |
| **VPS** | Ton serveur loué, allumé en permanence |
