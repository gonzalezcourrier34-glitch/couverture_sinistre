# Quatre comptes sur A et B (pour l'étape 2 du plan : faisabilité)

9 déc. 2026. Où se trouvent, dans les conditions générales de A et B, les tableaux, l'argent, les renvois et les
définitions. Nombres seulement, aucun texte des CG ; aucun appel payant. Script : `comptes_a_b.py` (lit les PDF, non
versionnés, et `data/base.sqlite` en lecture seule). Note voisine : `couverts_a_tort_causes.md`.

| | **A** (48 pages) | **B** (109 pages) |
|---|---|---|
| **1. Tableaux** (`find_tables()` par défaut) | 8, sur 8 pages : 2, 3, 11, 12, 18, 21, 30, 31 | 18, sur 13 pages : 2, 3, 18, 30, 31, 41, 49, 57, 60, 70, 72, 91, 98 |
| **2. Montants en euros** | 83 : 40 dans un tableau, 43 en prose | 93 : 22 dans un tableau, 71 en prose |
| Pourcentages | 10 : 8 dans un tableau, 2 en prose | 36 : 13 dans un tableau, 23 en prose |
| Pages avec € ou % | 20 sur 48 | 43 sur 109 |
| **3. Renvois rattachés dans la base** (v4) | 10 | 51 |
| Clauses qui citent un article | 22 sur 147 | 24 sur 293 |
| Clauses qui disent « voir », « ci-dessus », « ci-après » | 13 | 28 |
| Clauses qui renvoient aux conditions particulières | 17 | 51 |
| Clauses qui renvoient à une annexe / à un tableau | 6 / 3 | 5 / 1 |
| **4. Définitions du lexique** | 63 | 71 |
| Employées dans au moins une autre clause | 52 | 51 |
| Jamais employées ailleurs | 11 | 20 |
| Emploi : médiane / maximum | 2 / 66 | 2 / 149 |

## Ce qu'on en lit

- **L'argent n'est pas que dans les tableaux** : B écrit ses montants en prose à 3 contre 1 ; A moitié-moitié.
  L'extraction de la prose doit protéger les montants autant que celle des tableaux.
- **A écrit ses montants « EUR », jamais « € »** : un premier compte, qui ne cherchait que « € » et « euro », donnait 0
  pour A. La faisabilité doit noter ces écritures contrat par contrat.
- **Les conditions particulières sont le renvoi le plus fréquent** (51 clauses de B) : un document qu'on n'a pas,
  donc souvent « à préciser ». Rejoint 4 des couverts à tort passés.
- **A renvoie peu dans la base** (10 renvois rattachés) alors que 22 de ses clauses citent un article : renvois non
  reconnus par le découpage de la v4, ou écrits autrement ? À vérifier ; t-a16 venait d'un lien manquant dans A.
- **Les définitions servent** : environ 80 % sont employées ailleurs, l'une 149 fois dans B.

## Limites

- Tableaux : compte de `find_tables()` par défaut (M1), qui en rate et en coupe (mesure v3) : ordre de grandeur. Les
  pages 2-3 de chaque contrat sont probablement le sommaire.
- Montants : un nombre suivi de « € », « euro(s) » ou « EUR » ; dans un tableau si son bloc de texte touche le cadre
  d'un tableau trouvé.
- Renvois : recherche de mots dans le texte des clauses de la v4 ; « article 58 de la loi » compte aussi, alors que ce
  n'est pas un renvoi interne.
- Définitions : un terme compte comme employé s'il apparaît tel quel (sans accents, début de mot) dans une autre
  clause ; pluriels et synonymes mal comptés.
- Découpage en clauses de la v4 ; dans B, toutes les clauses sont rangées sous un faux titre racine.
