---
name: cardio
description: Analyse une sortie cardio d'Alexandre (course, trail, marche active) à partir d'intervals.icu, ou d'un export Garmin/Komoot en secours. Produit une analyse orientée grimpeur : pas d'objectif compétitif, focus récupération active, aérobie de base et gestion de l'effort.
---

Arguments attendus : aucun obligatoire. Fichier(s) d'activité (FIT, GPX, CSV Garmin Connect), capture ou copie texte des stats acceptés en secours.

## Contexte d'Alexandre

- Grimpeur principal, le cardio est **complémentaire** — pas de compétition running
- Objectif cardio : aérobie de base, récupération active, sortie plaisir
- Montre : Garmin Fenix 8
- Apps : Garmin Connect, Komoot
- Pas de cardio structuré → ne pas prescrire des zones complexes d'emblée

---

## Source principale : intervals.icu

1. `list_activities` pour trouver l'activité du jour (ou de la date donnée)
2. `get_activity` pour le détail et les intervalles
3. `get_activity_streams` seulement si utile (dérive cardiaque, régularité de l'allure)
4. `get_wellness` pour la FC de repos, la forme et la fatigue
5. Combiner avec le ressenti donné par Alexandre (le demander s'il manque)

Distances en m, durées en s, vitesses en m/s : convertir avant d'afficher.

Si intervals est indisponible ou si l'activité n'est pas encore arrivée, le dire et passer aux formats de secours ci-dessous. Ne jamais inventer une donnée absente.

---

## Formats acceptés — par ordre de richesse de données

### 1. Fichier FIT (recommandé)
Export depuis Garmin Connect → Activité → `···` → **Exporter au format FIT original**
Contient : GPS, FC (fréquence cardiaque), allure, cadence de pas, altitude, variabilité FC (HRV si activée), VO2max estimée.

**Comment le lire** :
```bash
# Avec python-fitparse (si installé)
pip install fitparse
python3 -c "
from fitparse import FitFile
fit = FitFile('activity.fit')
for record in fit.get_messages('record'):
    print({d.name: d.value for d in record})
"
```

### 2. Fichier GPX
Export depuis Garmin Connect ou Komoot → contient GPS + altitude + timestamps.
**Pas de données FC** sauf si la montre les a intégrées dans les extensions GPX.

**Comment le lire** : c'est du XML — le lire directement avec l'outil Read.

### 3. CSV Garmin Connect (laps / splits)
Export depuis Garmin Connect → vue détaillée → **Exporter CSV**
Contient : allure par km, FC moy/max par km, altitude gagnée par km.

**Comment le lire** : lire directement avec l'outil Read ou Bash.

### 4. Screenshot ou copie texte des stats
Garmin Connect → résumé de l'activité → copier les métriques visibles.
Minimum utilisable : distance, durée, FC moy, FC max, dénivelé +/-, allure moy.

---

## Analyse à produire

### A — Données brutes (synthèse)
- Distance, durée, dénivelé +/- 
- Allure moyenne et allure sur les segments clés
- FC moyenne, FC max, temps en zones (si disponible)
- Cadence moyenne (si disponible)

### B — Lecture orientée grimpeur
1. **Intensité réelle** — était-ce récupératif (Z1-Z2), modéré (Z3) ou dur (Z4+) ?
2. **Dénivelé vs FC** — la montée a-t-elle provoqué une dérive cardiaque ? Signe de manque d'aérobie de base ou de fatigue résiduelle
3. **Gestion de l'effort** — allure stable, positive split (départ trop vite) ou negative split (bien géré) ?
4. **Impact sur la récup escalade** — une sortie Z1-Z2 aide la récupération musculaire ; une sortie Z4+ la compromet

### C — Recommandation courte
- Cette sortie était-elle cohérente avec le cycle grimpe en cours ?
- Faut-il ajuster la prochaine sortie cardio (plus court, moins intense, plus de dénivelé) ?
- Signaler si la FC de repos post-sortie est élevée (signe de fatigue systémique)

---

## Enregistrement dans le carnet Obsidian

Sans carnet local (ex. Claude sur iPhone) : outils du connecteur « Intervals », selon la règle « Accès au carnet » du skill `coach`.

Créer le fichier : `~/Library/Mobile Documents/iCloud~md~obsidian/Documents/carnet d'entrainement/YYYY/Mois/JJ.MM.YYYY - cardio.md`

### Format cardio

```markdown
# Cardio — [type : course / trail / marche] ~[durée]

---

Départ : ___  |  Arrivée : ___

---

### Stats clés

- Distance : ___ km
- Durée : ___
- Dénivelé : +___ m / -___ m
- Allure moy : ___ /km
- FC moy : ___ bpm  |  FC max : ___ bpm
- Zones FC : Z1 ___% | Z2 ___% | Z3 ___% | Z4+ ___%

---

### Lecture coach

> [intensité réelle — 1 phrase]
> [impact récup grimpe — 1 phrase]
> [point à retenir pour la prochaine sortie]

---

#cardio #[course|trail|marche]
```

---

## Workflow d'exécution

1. **Chercher l'activité dans intervals** ; sinon identifier le format fourni par Alexandre (FIT / GPX / CSV / capture / texte)
2. **Extraire les métriques** : outils intervals, ou l'outil approprié au fichier (Read pour GPX/CSV, Bash + fitparse pour FIT)
3. **Calculer les zones FC** si les données brutes sont disponibles (zones Garmin par défaut : Z1<50%, Z2 50-60%, Z3 60-70%, Z4 70-80%, Z5>80% de FC max)
4. **Produire l'analyse** en 3 blocs (données, lecture, recommandation)
5. **Chercher la note du jour**, puis proposer d'écrire le bilan (dans la note existante, sinon nouveau fichier au format cardio). N'écrire qu'avec son accord.
6. Avec un carnet local, ouvrir dans Obsidian :
```bash
open "obsidian://open?vault=carnet%20d'entrainement&file=[chemin encodé URL]"
```

---

## Si la sortie révèle un symptôme à investiguer médicalement

Si Alexandre signale une anomalie physiologique pendant ou après la sortie (essoufflement disproportionné, FC qui ne redescend pas, douleur, malaise, sensation anormale, etc.) → **les fiches médicales (préparation RDV, comptes-rendus, résultats d'examens, notes d'investigation) ne vont PAS dans le carnet d'entrainement**.

Elles vont dans :
```
~/Library/Mobile Documents/iCloud~md~obsidian/Documents/Coffre obsidian/santé/
```

Convention de nommage :
- `JJ.MM.AAAA - fiche [spécialité].md` — préparation RDV spécialiste
- `JJ.MM.AAAA - CR [spécialité].md` — compte-rendu post-RDV
- `JJ.MM.AAAA - résultats [type examen].md` — résultats d'examens
- Titre descriptif sans date pour une note thématique d'investigation

Voir `Coffre obsidian/santé/_index.md` pour la convention complète et la frontière avec le carnet d'entrainement.

**Règle simple** : carnet d'entrainement = exécution sportive (séances, programme, sorties). Coffre obsidian/santé = surveillance médicale (symptômes, RDV, examens, blessures).
