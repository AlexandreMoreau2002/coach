# Mon système coach : comment tout fonctionne

État vérifié le 25 décembre 2026. Ce dépôt est public : ce document ne contient ni adresse du serveur, ni secret, ni donnée d'entraînement. Les exemples sont inventés.

**Pressé ?** Lis les parties 1 et 2, puis garde la partie 10 (« En cas de panne ») sous la main.

👉 Ce signe marque ce que **tu dois faire toi-même**. Tout le reste est automatique ou fait par Claude.

1. [Le système en une minute](#1-le-système-en-une-minute)
2. [Au quotidien](#2-au-quotidien)
3. [Où sont mes données](#3-où-sont-mes-données)
4. [La synchro du carnet](#4-la-synchro-du-carnet)
5. [Le connecteur « Coach »](#5-le-connecteur--coach-)
6. [Claude et Codex](#6-claude-et-codex)
7. [Les skills, et comment les modifier](#7-les-skills-et-comment-les-modifier)
8. [Historique et sauvegardes](#8-historique-et-sauvegardes)
9. [Parcours complets](#9-parcours-complets)
10. [En cas de panne](#10-en-cas-de-panne)
11. [Sécurité](#11-sécurité)
12. [Ce qui reste à faire](#12-ce-qui-reste-à-faire)
13. [Glossaire](#13-glossaire)

---

## 1. Le système en une minute

Qui fait quoi :

| Brique | Son rôle | Image |
|---|---|---|
| **Les skills** | **La méthode** : comment le coach réfléchit, questionne et écrit | Un mode d'emploi |
| **Le connecteur « Coach »** (MCP) | **L'accès** : il apporte à l'IA tes notes, tes stats et la méthode | Un guichet |
| **Les fichiers `.md`** | **La mémoire** : ton profil, ton programme, tes séances | Un cahier |
| **Obsidian** | **L'app** pour lire et remplir ces fichiers | Le stylo et les lunettes |
| **Garmin et intervals.icu** | **Les stats** : allure, fréquence cardiaque, sommeil | Un chronomètre |

Un fichier `.md` est un simple fichier texte. Obsidian l'affiche joliment, mais tes notes existent sans lui.

La mémoire est à trois endroits, chacun avec son utilité :

- **la copie centrale**, sur ton serveur : c'est elle que lit le coach ;
- **une copie sur chaque appareil** : c'est elle que tu remplis, même sans réseau ;
- **l'historique sur GitHub**, privé : il sert à revenir en arrière.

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
        notes <--> connecteur["Connecteur<br/>« Coach »"]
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
    notes --> github["Historique et<br/>sauvegardes"]
```

Quand tu demandes une séance, le connecteur transmet à Claude ou Codex les éléments du carnet utiles à ta demande. Claude Code peut aussi lire la copie locale du Mac.

---

## 2. Au quotidien

| Tu veux | Tu fais |
|---|---|
| Préparer une séance | 👉 Dis « coach, prépare ma séance de salle » ou « coach, prépare ma course » et réponds aux 3 questions |
| Remplir ta séance | 👉 Écris dans Obsidian, même sans réseau |
| Faire le bilan | 👉 Ouvre Obsidian quelques secondes, puis dis « coach, check ma séance » avec ton ressenti |
| Voir ce que Claude a écrit | 👉 Ouvre Obsidian, la note arrive |

👉 **Trois réflexes :**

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
| Skills et code du connecteur | Ce dépôt, public sur GitHub | Tout le monde : jamais de donnée perso ici |
| Sauvegardes du carnet | Dépôt GitHub privé et sauvegarde chiffrée hors du serveur | Toi |
| Notes médicales | `coffre de santé séparé`, dans iCloud | Toi. **Le connecteur n'y a pas accès** |

Les emplacements utiles :

```text
Sur le Mac
  ~/Obsidian/carnet/              ton carnet, dans Obsidian
  ~/claude-plugins/coach/         ce dépôt :
      skills/                       la méthode
      mcp/                          le connecteur, ses tests, son déploiement
      docs/                         cette doc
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
- Lors du test, la note a atteint la base du serveur en une seconde. Sur le Mac, elle est arrivée après la reprise de LiveSync dans Obsidian.
- Les réglages d'Obsidian (thème, plugins) ne sont pas synchronisés, seulement les notes.

**Deux modifications en même temps ?** Évite de modifier la même note à deux endroits avant qu'elle soit synchronisée. En cas de conflit, c'est dans Obsidian que tu tranches.

---

## 5. Le connecteur « Coach »

Le connecteur « Coach » est un petit programme sur ton serveur, allumé en permanence, même quand ton Mac est éteint. Il suit un standard appelé **MCP** (une prise commune entre une IA et un outil), que Claude et Codex comprennent tous les deux.

Il propose 12 outils, c'est-à-dire 12 actions que l'IA peut demander :

| Outil | Ce qu'il fait |
|---|---|
| `get_training_context` | Profil, programme, séances récentes et prévues, stats : tout en un appel |
| `get_coach_guide` | Le mode d'emploi du coach (la copie des skills) |
| `list_activities`, `get_activity` | Tes sorties et leur détail |
| `get_activity_streams` | La fréquence cardiaque et l'allure au fil de la sortie |
| `get_wellness` | Forme, fatigue, sommeil, fréquence cardiaque de repos |
| `list_notes`, `read_note`, `search_notes` | Trouver et lire tes notes |
| `create_note`, `edit_note` | Créer ou modifier une note |
| `delete_session` | Supprimer une note de séance non réalisée sur demande explicite |

**Ce qu'il ne peut pas faire :** supprimer une note autre qu'une séance datée au format Markdown, déplacer ou renommer une note, sortir du dossier du carnet, modifier tes données Garmin.

### Comment le connecteur détecte une note modifiée depuis sa lecture

Quand Claude lit une note avec `read_note`, le connecteur lui donne aussi une empreinte du texte, appelée `version`. Quand Claude demande une modification avec `edit_note`, il renvoie cette empreinte. Le connecteur la compare à celle du texte actuel.

```mermaid
flowchart TD
    A["Claude lit la note<br/>et reçoit sa version"] --> B["Claude propose un texte"]
    B --> C{"Tu es d'accord ?"}
    C -- non --> Z["Rien n'est écrit"]
    C -- oui --> D{"La note a changé<br/>depuis la lecture ?"}
    D -- non --> E["Modification enregistrée<br/>puis synchronisée"]
    D -- oui --> F["Modification refusée<br/>Claude doit relire la note"]
    F --> A
```

Si les versions correspondent, `edit_note` peut remplacer un passage qui apparaît une seule fois dans la note, y compris le texte entier. Le serveur vérifie la version. Le coach a pour consigne d'écrire uniquement à ta demande ou avec ton accord. Tu peux aussi régler Claude pour confirmer chaque écriture.

Pour une séance non réalisée, demande explicitement sa suppression. `delete_session` exige également la version obtenue avec `read_note`. Le profil et le programme sont protégés, et les activités Garmin / intervals.icu ne sont pas modifiées. La suppression du fichier se propage à tes appareils ; une récupération dépend des sauvegardes disponibles.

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
    app --> mcp["Connecteur « Coach »<br/>sur le serveur"]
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

**Codex** a ses propres fichiers dans `~/.codex/skills/` (`coach`, `seance`, `analyse-seances`, `recherche`, `coach-entrainement`). Ils sont courts et disent surtout : « demande les consignes au connecteur ». Pas besoin de recopier tes skills dedans. Son lanceur garde l'adresse secrète hors de `config.toml`, qui est versionné. Dans Codex, le connecteur s'appelle `coach`.

**ChatGPT sur téléphone** n'est pas branché et n'a pas été testé.

---

## 7. Les skills, et comment les modifier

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

Le fichier est sur ton Mac, et une copie est sur le serveur. **Déployer**, c'est mettre à jour la copie du serveur.

```mermaid
flowchart LR
    edit["Tu modifies<br/>skills/.../SKILL.md"] --> cc["Claude Code sur ce Mac<br/>à jour à la prochaine session"]
    edit --> commit["git commit"] --> deploy["mcp/scripts/<br/>deploy-prod.sh"]
    deploy --> srv["Copie du serveur"]
    srv --> tel["Claude iPhone et web, Codex<br/>à jour"]
    commit --> push["git push"] --> gh["GitHub<br/>historique seulement"]
```

Tant que tu n'as pas commité **et** déployé, ton iPhone et Codex utilisent l'ancienne version. Pousser sur GitHub ne suffit pas.

### Modifier un skill

👉 Le plus simple : demande à Claude Code « modifie le skill seance pour…, puis déploie ». À la main :

```bash
cd ~/claude-plugins/coach
# Modifie skills/seance/SKILL.md, puis essaie sur le Mac dans une nouvelle session.
git add skills/seance/SKILL.md
git diff --cached -- skills/seance/SKILL.md
git commit -m "feat(seance): ajouter un échauffement" -- skills/seance/SKILL.md
git push
mcp/scripts/deploy-prod.sh
```

Le script affiche « Déploiement … lancé ». Le serveur poursuit l'installation en arrière-plan. Une fois le connecteur redémarré, ouvre une **nouvelle** conversation pour vérifier le changement.

### Modifier le connecteur

Même dépôt et même script. On lance simplement les tests avant de commiter :

```bash
cd ~/claude-plugins/coach
uv run --no-project --python 3.12 --with pytest --with 'mcp>=1.2,<2' --with 'httpx>=0.27' python -m pytest -q mcp/tests
```

Le code est dans `mcp/server.py` (les outils) et `mcp/carnet.py` (l'accès au carnet).

### Ce que fait le script de déploiement

1. Il refuse de partir s'il reste une modification non commitée dans le dépôt.
2. Il envoie au serveur le dernier commit : le connecteur et les 7 skills, ensemble.
3. Le serveur reconstruit le connecteur et le redémarre. Le carnet n'est pas touché.

**Revenir en arrière :** annule le commit fautif avec `git revert`, puis relance le script.

---

## 8. Historique et sauvegardes

**Versionner**, c'est garder chaque ancienne version. **Synchroniser**, c'est avoir la même chose partout. La synchro ne protège pas d'une erreur : elle la recopie. C'est l'historique qui te sauve.

### Trois dépôts, trois rôles

| Dépôt GitHub | Contenu | Visibilité | Qui enregistre |
|---|---|---|---|
| `coach` | Skills, plugin, connecteur, cette doc | Public | Toi ou Claude, à la main |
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

## 9. Parcours complets

### Parcours 1 : une séance de salle

```mermaid
sequenceDiagram
    actor Toi
    participant O as Obsidian
    participant C as Claude
    participant K as Connecteur
    participant N as Carnet du serveur
    Toi->>C: coach, prépare ma séance de salle
    C->>K: contexte d'entraînement
    K->>N: profil, programme, séances
    K-->>C: tout en une fois
    C->>Toi: 3 questions, une par une
    Toi->>C: en forme, rien à signaler, 1 h
    C->>K: crée la note de la séance
    K->>N: nouveau fichier .md
    N-->>O: la note arrive par la synchro
    Toi->>O: à la salle, tu remplis tes charges
    O-->>N: tes charges repartent au serveur
    Toi->>C: check ma séance + ressenti
    C->>K: lit la note
    C-->>Toi: retour court, et « je l'écris ? »
    Toi->>C: oui
    C->>K: modifie la note, avec sa version
    K->>N: bilan ajouté
```

1. 👉 **La demande.** Dis « coach, prépare ma séance de salle » et réponds aux 3 questions sur ta forme, tes douleurs et le temps disponible.
2. **La préparation.** Le coach choisit les exercices d'après ton programme et tes dernières charges, puis crée `2026/Décembre/30.12.2026 - salle dos.md` avec des cases à cocher et des blancs.
3. 👉 **La séance.** Ouvre Obsidian : la note arrive. Coche et remplis tes charges. Sans réseau, ça marche aussi.
4. 👉 **Le retour.** Rouvre Obsidian avec du réseau pour que tes charges partent.
5. 👉 **Le bilan.** Dis « coach, check ma séance, dernière série trop lourde ».
6. **La réponse.** Le coach lit **tes charges dans la note** (la montre ne les connaît pas), te fait un retour court et demande avant d'écrire.

### Parcours 2 : une course à pied

```mermaid
sequenceDiagram
    actor Toi
    participant C as Claude
    participant K as Connecteur
    participant I as intervals.icu
    participant N as Carnet du serveur
    Toi->>C: coach, prépare ma course
    C->>K: contexte d'entraînement
    K->>N: profil, programme, séances
    K-->>C: contexte et stats récentes
    C->>Toi: 3 questions, une par une
    Toi->>C: en forme, aucune douleur, 45 min
    C->>K: crée la note de la course
    K->>N: séance prévue
    Note over Toi: tu cours avec la montre
    Note over I: la montre envoie la sortie<br/>via Garmin Connect
    Toi->>C: check ma course + ressenti
    C->>K: contexte et sortie du jour
    K->>I: distance, allure, fréquence cardiaque
    K->>N: note prévue, programme
    K-->>C: les chiffres et la note
    C-->>Toi: retour court, et « je l'écris ? »
    Toi->>C: oui
    C->>K: modifie la note, avec sa version
    K->>N: bilan ajouté
    Note over N: arrive sur tes appareils
```

1. 👉 **La demande.** Dis « coach, prépare ma course » et réponds aux 3 questions.
2. **La préparation.** Le coach crée la note : durée, allure visée, consignes.
3. 👉 **La course.** Lance l'activité sur ta montre. Rien à noter pendant.
4. **Les stats.** La montre envoie la sortie à Garmin Connect, qui la passe à intervals.icu. C'est automatique.
5. 👉 **Le bilan.** Ouvre Obsidian quelques secondes, puis dis « coach, check ma course. Jambes lourdes au début, bien ensuite ».
6. **La réponse.** Le coach compare le prévu, les chiffres et ton ressenti, puis propose d'écrire le bilan.

**La différence avec la salle :** en course, les chiffres viennent de la montre. En salle, ils viennent de ce que tu écris.

Si la sortie manque, la synchro peut être en retard ou intervals.icu en panne. 👉 Réessaie dans quelques minutes ou donne au coach un export Garmin.

### Exemple : changer une règle du coach

Tu veux que le coach propose toujours un échauffement. C'est **la méthode** qui change : modifie `skills/seance/SKILL.md`, commite et déploie (voir [partie 7](#7-les-skills-et-comment-les-modifier)).

Pour une info **sur toi** (nouvel objectif, matériel), c'est **la mémoire** qui change : 👉 modifie `_profil.md` ou `_programme.md` dans Obsidian. Pas de déploiement, c'est pris en compte dès la synchro.

### Exemple : j'ai effacé une note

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
    N1 -- oui --> N3["Quitte et rouvre Obsidian,<br/>puis vérifie que LiveSync est actif"]
    Q -- "une sortie" --> S1{"Elle est dans<br/>Garmin Connect ?"}
    S1 -- non --> S2["Synchronise la montre"]
    S1 -- oui --> S3["Regarde sur intervals.icu,<br/>sinon donne un export"]
    Q -- "tout" --> T1["Connecteur coupé<br/>ou adresse changée"]
```

| Problème | Conséquence | Quoi faire |
|---|---|---|
| Pas de réseau | Tu écris quand même | Rouvrir Obsidian plus tard |
| Une note n'arrive pas sur le Mac, Obsidian pourtant ouvert | Obsidian peut perdre la connexion, par exemple après une mise en veille | 👉 Quitter Obsidian (Cmd+Q) et le rouvrir |
| Synchro en panne | Chaque appareil garde sa copie, plus rien ne circule | La relance est tentée chaque heure, sinon demander à Claude Code |
| Connecteur en panne | Plus de coach sur iPhone ni de stats | Claude Code lit encore le carnet local |
| intervals.icu en panne | Plus de stats automatiques | Donner un export FIT, GPX ou CSV, ou une capture |
| Serveur perdu | Plus de synchro ni de coach mobile | Tes notes restent sur tes appareils et dans les sauvegardes |
| Skill modifié sans effet sur iPhone | Ancienne version sur le serveur | Commiter, puis `mcp/scripts/deploy-prod.sh` |

La phrase à donner à Claude Code : « le carnet ne se synchronise plus, lis `~/.claude/docs/vps-ovh.md` et regarde ce qui bloque ». Pour le détail technique, voir [la doc du connecteur](../mcp/README.md) et [celle de la synchro](../mcp/docs/carnet-livesync/fonctionnement.md).

---

## 11. Sécurité

- **L'adresse du connecteur est une clé.** Qui la possède peut lire et modifier ton carnet et lire tes stats. Ne la colle ni dans une conversation, ni dans un dépôt, ni sur une capture d'écran.
- **Si elle fuite :** demande à Claude Code de changer le secret. 👉 Il faut ensuite mettre à jour l'adresse dans Claude **et** dans `~/.config/coach-mcp/` pour Codex.
- **L'adresse de configuration LiveSync et sa phrase secrète** ouvrent la synchro : garde-les dans ton gestionnaire de mots de passe.
- **Sur le serveur, les notes sont lisibles en clair.** C'est obligatoire pour que le coach les lise. Quelqu'un qui prendrait le contrôle du serveur pourrait donc les lire.
- **Ce que le coach lit passe par Anthropic ou OpenAI**, comme le reste de tes conversations.
- **Pas de note médicale dans le carnet**, elle deviendrait visible par le connecteur.

---

## 12. Ce qui reste à faire

| Élément | État au 25 décembre 2026 |
|---|---|
| Connecteur « Coach » sur le serveur | Vérifié : 11 outils, profil, programme et stats lus |
| Copie des skills sur le serveur | Vérifiée : identique à ce dépôt |
| Codex | Vérifié dans une vraie conversation : profil, programme et dernière activité lus |
| Sauvegarde horaire | Vérifiée : passages automatiques réussis |
| Écriture d'une note par le connecteur | Vérifiée jusqu'à la base du serveur, en 1 seconde |
| Synchro du Mac perso | Vérifiée après ouverture du coffre `carnet` dans Obsidian. La note d’essai est arrivée. 👉 Supprime-la toi-même après le contrôle sur iPhone |
| Nom du connecteur dans Claude | 👉 Le renommer « Coach » dans les réglages de Claude |
| iPhone | 👉 Ouvre Obsidian, attends la synchro et vérifie que la note d’essai apparaît. Dans Claude, demande « coach, lis mon profil, mon programme et ma dernière activité Garmin sans rien écrire » |
| Mac du travail | 👉 Suivre [mac-travail.md](../mcp/docs/carnet-livesync/mac-travail.md). L'adresse initiale expire **le 31 décembre 2026 au soir**. Si elle a expiré, demande à Claude sur le Mac perso de générer une nouvelle adresse. |

---

## 13. Glossaire

| Mot | En clair |
|---|---|
| **Connecteur** | Le programme du serveur qui relie l'IA à ton carnet et à tes stats |
| **Coffre** (vault) | Un dossier de notes ouvert dans Obsidian |
| **Commit** | Une photo de tes fichiers à un instant donné |
| **CouchDB** | La base du serveur où passent les notes chiffrées |
| **Dépôt** (repo) | Un dossier dont Git garde l'historique |
| **Déployer** | Installer la nouvelle version sur le serveur |
| **Fichier `.md`** (Markdown) | Un fichier texte avec une mise en forme légère |
| **intervals.icu** | Le site qui reçoit tes stats Garmin et les donne au connecteur |
| **LiveSync** | Le plugin Obsidian qui synchronise le carnet |
| **MCP** | Le standard qui permet à une IA d'utiliser des outils extérieurs. Par extension, le connecteur « Coach » |
| **Obsidian** | L'app qui affiche et modifie tes fichiers `.md` |
| **Plugin** | Un paquet de skills et de réglages pour Claude Code |
| **Pousser** (push) | Envoyer ses commits sur GitHub |
| **Skill** | Un mode d'emploi que l'IA lit avant d'agir |
| **VPS** | Ton serveur loué, allumé en permanence |
