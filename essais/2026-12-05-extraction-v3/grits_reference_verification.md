# GriTS-Top : vérification de l'implémentation de référence

Faite le 9 déc. 2026, **après le verrou de la vérité et avant tout passage d'outil** (étape 2 du plan de lancement).
Aucune sortie d'outil ni aucun texte de CG n'entre dans cette vérification : seulement des grilles inventées.

## Pourquoi
Les critères v3 (partie « Mesures », G) demandent GriTS-Top « par l'implémentation de référence (dépôt
`table-transformer` de Microsoft, `grits.py`) ». Or le seuil 0,95 avait été vérifié le 5 déc. avec `grits_essai.py`,
qui est une **réécriture** d'après l'article (Smock, Pesala, Abraham, ICDAR 2023) et ce code, pas le code lui-même.
Il fallait donc s'assurer que la référence donne les mêmes valeurs avant de s'en servir pour la mesure.

## Démarche
1. **Source** : `src/grits.py` du dépôt public `microsoft/table-transformer` (branche `main`), téléchargé le 9 déc.
   2026, avec sa licence (MIT, Microsoft Corporation). 497 lignes ; SHA-256
   `75c13031657252c251f5d0b483aca2601e229a06d46e60d0aa3c739418f543d7`.
2. **Lecture** : sa fonction `grits_top(vraie, rendue)` prend la même forme de grille que notre essai : pour chaque
   position (rangée, colonne), l'étendue relative de la case qui la couvre, `[c0 - c, r0 - r, c1 - c, r1 - r]`
   (fonction `cells_to_relspan_grid` du même fichier). Elle rend un quadruplet ; le premier élément est le score.
3. **Une adaptation, sans toucher au code** : la référence a été écrite pour l'ancienne bibliothèque `fitz`. Avec
   PyMuPDF 2.2, sa fonction `iou` plante si on lui passe un tableau numpy de nombres (`Rect` n'accepte plus un
   tableau numpy). On lui passe donc des grilles dont chaque case est une **liste** (tableau numpy d'objets).
4. **Comparaison** (`grits_comparaison.py`) : les mêmes grilles données aux deux implémentations : les 4 essais des
   critères, les 3 grilles « pour situer le seuil » de `grits_essai.py`, et les 2 grilles plus grandes citées dans
   la « limite constatée » des critères.

## Résultat : identique

| Grille d'essai | `grits_essai.py` | Référence |
|---|---|---|
| 1. copie exacte | 1,0000 | 1,0000 |
| 2. en-tête sur 2 colonnes rendu en 2 cases (doit passer) | 0,9667 | 0,9667 |
| 3. deux rangées confondues (doit échouer) | 0,8889 | 0,8889 |
| 3 bis. case sur 2 rangées rendue une rangée trop haut (doit échouer) | 0,9444 | 0,9444 |
| en-tête sur 2 colonnes rendu en 2 cases | 0,9667 | 0,9667 |
| en-tête sur 3 colonnes rendu en 3 cases | 0,9333 | 0,9333 |
| en-tête sur 6 colonnes rendu en 6 cases | 0,8333 | 0,8333 |
| 15 rangées, deux rangées confondues | 0,9655 | 0,9655 |
| 10 rangées, case fusionnée décalée d'une rangée | 0,9722 | 0,9722 |

Écart maximal : 1,1 × 10⁻¹⁶ (arrondi de la machine). Les 4 valeurs notées dans les critères (1,000 / 0,967 / 0,889 /
0,944) et la limite constatée (0,966 à 15 rangées, 0,972 à 10 rangées) sont confirmées par le code de référence.

## Ce qui en découle
- Le calcul de la mesure (`calcul_v3.py`) emploie la **référence** pour G, avec la même adaptation (cases en listes) ;
  `grits_essai.py` reste la trace de la vérification du seuil.
- Proposé à Stéphane : copier la référence telle quelle dans l'essai (`grits_reference.py`), avec sa licence à côté
  (`grits_reference_LICENSE.txt`), et noter son empreinte.

## Refaire la vérification
```
uv run --no-project --python 3.12 --with pymupdf==2.2 --with numpy python -I -W ignore essais/2026-12-05-extraction-v3/grits_comparaison.py <chemin de grits.py> essais/2026-12-05-extraction-v3
```
