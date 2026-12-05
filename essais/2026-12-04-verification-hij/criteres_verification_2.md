# Vérification de la première passe, deuxième série (P1 à P4 de SCHEMA.md, décision 28, version du 2026-12-04)

Écrit avant que les nouveaux PDF soient déposés (version 2, après les remarques de Stéphane du 2026-12-04).
À valider par Stéphane.

## Les PDF : trois, ni plus ni moins
- **Trois** conditions générales habitation **jamais vues**, déposées par Stéphane **après** la validation de ces
  critères, anonymisées `assureur_h_…`, `assureur_i_…`, `assureur_j_…`, non versionnées. Tout autre fichier est
  ignoré par la mesure.
- Souhaité : au moins un PDF avec des listes à puces.
- **Aucun PDF scanné n'est ajouté dans cette série.** Le critère 2 n'y est donc pas mis à l'épreuve : il reste
  ouvert (voir plus bas).
- Je n'ouvre pas ces PDF avant la mesure, sauf pour fabriquer la page d'annotation (vignettes et images), sans
  calculer aucune règle.

## Les règles
P1 à P4 exactement comme écrits dans SCHEMA.md le 2026-12-04, sans aucun réglage. Application, bloc par bloc :
- **Blocs** de PyMuPDF (`get_text("dict")` pour les blocs, `rawdict` pour leurs caractères). Un caractère ou un mot
  est invisible si son centre tombe dans un morceau de texte en mode 3 ou d'opacité nulle (`get_texttrace`).
- **P2** (page) : au moins un caractère invisible hors espaces ; toute la page part.
- **P3** (bloc), sur les caractères visibles du bloc (lignes jointes par une espace). Sont « illisibles », et
  **seulement eux** :
  - la catégorie Unicode **Co** (zone privée) ;
  - la catégorie Unicode **Cc** (contrôle), sauf les blancs (tabulation, fin de ligne : `str.isspace()`) ;
  - **U+FFFD**.
  **Ne sont pas illisibles** : la catégorie **Cf** (format : trait d'union conditionnel U+00AD, espace sans
  chasse U+200B, liants U+200C et U+200D, U+FEFF, marques de sens d'écriture), la catégorie **Cn** (non
  attribuée) et la catégorie **Cs** (demi-codets). Un caractère Co ou Cc compte s'il est dans une suite d'au moins 3
  caractères illisibles, ou entre deux caractères qui ne sont pas des espaces ; U+FFFD compte toujours. Plus de 1 %
  des caractères visibles du bloc.
- **P4** (bloc) : mots visibles (`get_text("words")`), dans l'ordre ; un mot compte s'il fait partie d'une suite d'au
  moins 3 mots d'une seule lettre (ponctuation de bord retirée) ; plus de 5 % des mots du bloc.
- **P1** (chaque placement d'image) : aucun mot visible dont le centre tombe dans l'image → PP-OCR (200 dpi,
  réglage R0, carte graphique), une fois par page ; au moins une ligne de confiance ≥ 0,60 dont le centre tombe
  dans l'image → l'image est reconnue.

## La vérité, en deux temps, toujours à l'aveugle
1. **Avant la mesure**, page locale comme pour E, F, G (aucun résultat des règles affiché) : pour chaque image
   différente, « contient du texte » ou non ; pour chaque PDF, les pages scannées.
2. **Après la mesure, pour le texte des blocs.** Une page locale montre une liste de blocs, chacun avec son image et
   le texte que PyMuPDF en tire ; Stéphane dit **abîmé** ou **propre**. La liste mélange, sans dire lesquels sont
   lesquels :
   - **tous** les blocs envoyés en reconnaissance par P3 ou P4 ;
   - **autant** de blocs non envoyés, tirés au hasard parmi les blocs de texte des pages natives (graine fixe
     20261204), **et au moins 30** ;
   - mélangés dans un ordre tiré au hasard (même graine). Aucune règle, aucun compte n'est affiché sur la page.
   Le jugement ne peut donc pas s'appuyer sur « ce bloc a été déclenché ».

## Critères (une seule passe)
1. **Aucun bloc natif propre envoyé en reconnaissance** : 0 bloc déclenché par P3 ou P4 jugé « propre ».
2. **Toutes les pages scannées envoyées** (par P2 ou P1) : 0 page scannée laissée en natif.
   **Non mis à l'épreuve dans cette série : aucun PDF scanné ajouté. Il reste ouvert.** Il sera noté « non testé »
   dans `docs/METRIQUES.md`, jamais « réussi » (sans page scannée, « 0 page laissée en natif » est vrai tout seul).
   Si l'annotation trouve malgré tout des pages scannées, le critère s'applique à elles.
3. **Tous les placements d'images avec texte reconnus** : 0 manqué.
4. **Images sans texte** : sur les placements d'images jugées « pas de texte », **au plus 5 % reconnus, et au plus 1
   placement si ces placements sont moins de 20**. Une image répétée sur plusieurs pages compte à chaque page.

## Comptés à part, sans critère
- La règle qui a décidé pour chaque bloc et chaque page.
- Les blocs déclenchés par P3 ou P4 et jugés « abîmés » (ce que les règles doivent attraper).
- **Les blocs non déclenchés et jugés « abîmés »** : des textes abîmés que les règles ne voient pas. C'est un
  sondage de la limite ci-dessous, pas une mesure complète ; chacun est noté dans `docs/METRIQUES.md`.
- La durée de PP-OCR ; les images différentes reconnues à tort (en plus des placements).

## Limite connue
Un bloc au texte abîmé que P3 et P4 ne déclenchent pas n'est vu que s'il tombe dans le tirage du point 2 de la
vérité. Cette mesure vérifie surtout que les règles ne se trompent pas sur du texte propre.

## Si un critère échoue
L'échec est noté tel quel dans `docs/METRIQUES.md`, avant toute correction. Une règle corrigée d'après cette série
ne pourra pas être vérifiée sur elle.

## Affichage
Des comptes, des numéros de page et des identifiants ; jamais le texte des CG dans le terminal. Les pages
d'annotation restent locales (`data/lecture/*.prive.*`). Aucun appel payant.
