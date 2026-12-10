"""Les règles de lecture du projet, versionnées dans le code (bdd/SCHEMA.md, décision 36).

Une règle de lecture décide quelque chose sur un PDF lu : l'aiguillage choisit le type de chaque bloc et l'outil qui
le lira (étape 6 du plan), un contrôle émet un signal (étape 8). Ce sont des règles du projet, pas des outils : leur
nom et leur version sont notés dans `lecture.methode`, et la base garde le nom de la branche qui a décidé
(`bloc.regle_aiguillage`) ou celui du contrôle (`controle_document.regle`, `version_regle`), jamais le contenu.

- **Une règle = un module** de ce paquet, enregistré dans `REGLES` avec **sa version**. Le module déclare
  `FICHIERS` : les modules dont il dépend (code partagé), liste vide s'il n'en a pas. L'empreinte de la règle couvre
  son module et ces fichiers.
- **Le manifeste** `config/versions_regles.json` : pour chaque règle, sa version, l'empreinte de son code et ses
  fichiers. **L'archive** `docs/regles/<règle>/<version>/` garde le code de chaque version, jamais réécrit.
- **Garde-fou** (test, donc CI, et `couverture versions`) : il échoue si le code d'une règle change sans que sa
  version monte, si le manifeste est en retard ou si une version n'est pas archivée.
- **À l'enregistrement** d'une lecture, une règle dont le code ne correspond pas au manifeste est refusée : aucune
  lecture faite avec du code non versionné n'entre dans la base (versionnage.verifier_lecture).

Pour modifier une règle : changer son code, augmenter sa version ici, puis `couverture versions --manifeste`.
"""

from __future__ import annotations

# nom → (module, version). Vide tant qu'aucune règle n'est écrite : l'aiguillage viendra à l'étape 6, les contrôles à
# l'étape 8 du plan (docs/FEUILLE_DE_ROUTE.md).
REGLES: dict[str, tuple[str, str]] = {}
