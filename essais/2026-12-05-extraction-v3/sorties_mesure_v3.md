# Règles de sortie de la mesure v3 (ce qu'on décide selon les résultats)

Écrites le 9 déc. 2026, à la demande de Stéphane, **après l'annotation et avant tout passage d'outil et tout calcul**.
Elles disent ce qu'on fera des résultats ; elles ne changent ni les critères v3 (`criteres_extraction_v3.md`,
figés), ni les seuils, ni la lecture pondérée (`lecture_ponderee.md`). Elles complètent la partie « Si un seuil
échoue » des critères, qui dit seulement qu'un outil corrigé d'après ces pages ne peut pas être vérifié sur elles.

**Pourquoi.** La mesure ne boucle pas : une passe par outil, sur une vérité verrouillée. Mais après la mesure, on
peut être tenté de corriger un outil et de remesurer jusqu'à ce que ça passe. Ces règles fixent d'avance quand on
s'arrête, pour que la décision ne soit pas prise en voyant les chiffres.

## 1. Ce que veut dire « passer un niveau »
- Un outil **passe un niveau** s'il est acceptable pour ce niveau selon la partie « Seuils » des critères v3, pour
  **chaque mesure qui s'y applique** : L, O et T sur toute page ; G et C seulement sur les pages qui ont un tableau
  dans la vérité. Une mesure sans rien à mesurer sur un niveau (par exemple L et O sur B-108, sans ligne) ne compte
  ni pour ni contre.
- Rappel des critères : **T échoue d'office pour M1 et M1-max**. Ces deux outils ne peuvent donc passer aucun niveau ;
  ils servent de repère (ce que donne l'outil brut), pas de candidats.
- Un niveau marqué « peu de pages » (N1 et N3, 4 pages mesurées sur 6 ; voir le compte rendu) est jugé comme les
  autres, et la réserve est écrite à côté.

## 2. Les sorties, dans l'ordre où on les regarde
1. **Adopté.** Un outil passe **N1, N2, N3 et N4**. Il devient l'outil de l'étage 1 (le document) ; la boucle
   s'arrête.
2. **Adopté avec réserve.** Aucun outil ne passe les quatre niveaux, mais un outil passe **N2 et N4** (à eux deux
   97 % des pages du tirage, `lecture_ponderee.md`). Il devient l'outil de l'étage 1 ; chaque niveau raté est écrit
   comme une **limite** (sur ce genre de page, l'outil n'est pas sûr) ; la boucle s'arrête.
3. **Une correction, une seule.** Aucun outil ne remplit 1 ou 2. On corrige **un seul outil**, celui qui est le
   plus proche (règle 3), **une seule fois**, puis on le mesure sur des pages jamais vues (règle 4).
   - Si l'outil corrigé remplit 1 ou 2 sur ces pages : il est adopté (avec réserve, s'il y a lieu).
   - Sinon : sortie 4.
4. **Arrêt.** On garde l'outil le plus proche de la mesure v3 (règle 3), avec tous ses niveaux ratés écrits comme
   limites, et on passe à l'étage 2 **sans autre correction ni autre mesure de l'étage 1**. Toute nouvelle tentative
   sur l'étage 1 serait une nouvelle mesure, avec de nouveaux critères écrits avant, sur de nouvelles CG.

## 3. Départager les outils
- **Plusieurs outils remplissent la même sortie (1 ou 2)** : on prend **le plus simple**, dans l'ordre M2, puis M3
  (M3 ajoute des règles à la sortie de M2 : à résultat égal, la chaîne la plus courte gagne). M1 et M1-max n'y
  entrent pas (T échoue d'office). Mistral OCR, s'il est mesuré avec l'accord de Stéphane, passe après M3 (payant).
- **« Le plus proche »** (sorties 3 et 4) : l'outil candidat (M2 ou M3) qui passe le plus de couples (niveau,
  mesure), parmi ceux qui s'appliquent ; à égalité, celui qui a le meilleur résultat pondéré de L
  (`lecture_ponderee.md`) ; encore à égalité, le plus simple.

## 4. La correction unique et sa vérification
- **Ce qu'on corrige** : la cause des échecs, cherchée après le calcul (partie « Compte rendu » des critères), de
  façon générale (pas une règle pour une page). La correction est écrite, puis l'outil corrigé est **gelé**
  (empreinte notée) **avant** de voir les pages de vérification.
- **Sur quelles pages** : la **réserve C**, les 46 pages natives de la CG C jamais montrées
  (`protocole_tirage.md`, erratum ; `vues_apres_v3.json`). Tirage et annotation selon les mêmes règles que la v3
  (`protocole_tirage.md`, `annotation_precisions.md`), avec une nouvelle graine écrite avant. La réserve ne sert
  qu'**une fois**.
- **Limite connue d'avance** : 46 pages d'une seule CG ne rempliront sans doute pas tous les niveaux (les N1, N3 et
  N4 sont rares). On mesure ce que la réserve donne ; un niveau sans page n'est pas vérifié, et c'est écrit. Si la
  réserve ne donne aucune page N2 ou N4, la sortie 2 ne peut pas être vérifiée : sortie 4.

## 5. Ce qui ne se fait pas
- Corriger un outil et le remesurer sur les 21 pages de la v3.
- Changer un seuil, une précision d'annotation ou un niveau après avoir vu un résultat.
- Corriger une deuxième fois après l'échec de la correction unique.
