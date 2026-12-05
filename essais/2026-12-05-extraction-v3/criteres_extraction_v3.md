# Mesure de l'extraction des pages, par niveau de difficulté (première passe, décision 28)

Version 3, **validée par Stéphane le 5 déc. 2026**, avant tout tirage ; plus aucune retouche (empreinte notée dans
`essais/README.md`). Écrite avant tout tirage et tout calcul. Complétée le
même jour, avec son accord : échecs « rien rendu » et « mal rendu » rendus à part, variante M1-max, place de M3 ; puis
ses décisions : vérité écrite par lui seul, N5 non testé, M3 écrite avant le tirage, seuils (argent strict, grille
assouplie), titres dans M3 seulement. Inspirée de la
méthode de M. Ahmad (« A Comparative Analysis of Data Extraction Tools for Complex Financial Documents », Åbo
Akademi, 2026), sans ses deux défauts : vérité faite à partir du premier jet d'un outil mesuré, échecs écartés des
moyennes.

## Ce qu'on veut savoir
Pour chaque outil et chaque niveau de difficulté : les **lettres** sont-elles justes, le texte sort-il **dans l'ordre**,
la **grille** des tableaux est-elle juste, le **contenu des cases** est-il juste, le **plan des titres** est-il retrouvé ;
à quel **coût** et en combien de **temps**.

## Ce qui change par rapport à la version 2
- La vérité est **écrite par Stéphane sur l'image seule** : aucun texte, aucun bloc, aucune grille venant d'un outil
  n'est montré pendant l'annotation. La version 2 jugeait ce que rendaient les outils.
- Les mesures ne dépendent plus de la découpe en blocs de chaque outil (lignes repérées dans tout le texte rendu).
- Les pages sont classées par **niveau**, et les résultats sont rendus par niveau.
- Le **plan des titres** et le **coût** sont mesurés.

## Niveaux (attribués par page, par Stéphane, sur l'image seule, avant tout passage d'outil)
- **N1 texte simple** : paragraphes, une ou deux colonnes, sans liste ni tableau.
- **N2 listes** : puces, énumérations, retraits, encadrés de texte.
- **N3 tableau simple** : au moins un tableau, sans case fusionnée.
- **N4 tableau à cases fusionnées** : au moins un tableau avec une case sur plusieurs rangées ou colonnes.
- **N5 page scannée** : la page est une image (quel que soit son contenu).
- Une page native prend le niveau le plus haut qu'elle contient (N4 > N3 > N2 > N1).
- Est un **tableau** (comme en version 2) : un contenu en rangées et colonnes où la place d'une case dit à quoi elle se
  rapporte. Un encadré d'une seule colonne n'en est pas un.

## Pages
- **Jamais vues** : sont exclues toutes les pages déjà tirées ou jugées (`tirage_pages.json`, `tirage-structure`,
  vérités de la première passe et des blocs, pages regardées pendant la recherche des causes).
- **Tirage** à graine fixe, une page à la fois au hasard parmi A à J ; Stéphane classe chaque page tirée jusqu'à
  **6 pages par niveau** de N1 à N4 (au plus 2 pages d'une même CG par niveau). Les pages tirées en trop dans un
  niveau déjà plein sont écartées, sans être montrées aux outils. Aucun outil ne sert à choisir les pages.
- **N5 : non testé** (décision de Stéphane). Il n'existe plus de page scannée jamais vue : les 7 pages scannées du
  corpus (C) ont toutes servi. Pas de « scan simulé » (page native dessinée en image) : il ne ressemble pas à un vrai
  scan. N5 sera mesuré quand de nouvelles CG scannées existeront.
- **Total visé** : 24 pages natives (6 par niveau, de N1 à N4).

## Annotation (vérité de référence, sans brouillon)
**Stéphane écrit seul toute la vérité**, grilles comprises : aucun premier jet, d'aucun outil, mesuré ou non (sa
décision ; c'est la limite de la thèse, dont la vérité part d'un premier jet de l'outil qui gagne).
Une page locale (`data/lecture/extraction.prive.html`, non versionnée) montre **l'image de la page seule**. Pour
chaque page, Stéphane écrit :
- **Lignes** : 8 repères (points) tirés au hasard sur la page (graine fixe). Pour chacun, il recopie la ligne de texte
  qui passe sous le repère (s'il n'y en a pas, la plus proche au-dessous, dans la même colonne), **telle qu'elle est
  écrite**, avec ses tirets de fin de ligne. Puis il donne l'**ordre de lecture** de ces 8 lignes. Les repères qui
  tombent dans un tableau sont retirés (les tableaux ont leurs propres mesures).
- **Titres** : chaque titre de la page, recopié, avec son niveau (1 chapitre, 2 article ou garantie, 3 sous-partie).
- **Tableaux** : pour chacun, la **grille** (nombre de rangées et de colonnes, et chaque case fusionnée avec son
  étendue), puis le **texte de 5 cases** tirées au hasard dans cette grille, avec l'en-tête de leur rangée et de leur
  colonne (la case de gauche et la case du haut qui disent à quoi elle se rapporte).
- Durée estimée : 5 min par page sans tableau, 15 min par page avec tableau ; environ **5 h** en tout, en plusieurs fois.
- La référence est exportée dans `data/lecture/verite-extraction.prive.json`.

## Normalisation (la même pour tous les outils, minimale)
Unicode NFC ; ligatures (ﬁ, ﬂ…) en lettres ; apostrophes et espaces typographiques ramenés à `'` et à l'espace ;
plusieurs espaces en un ; une puce en début de ligne retirée des deux côtés ; espaces entre deux chiffres retirées
(« 1 500 » = « 1500 »). **Gardés tels quels** : majuscules, accents, ponctuation, chiffres, `€`, `%`. Contrairement à
la thèse, on ne met pas en minuscules et on ne retire pas les symboles : « 10 % » et « 10 € » ne sont pas la même
franchise.

## Mesures (par outil et par niveau)
- **L lettres** : pour chaque ligne de référence, le passage le plus proche dans tout le texte rendu par l'outil ; taux
  d'erreur par caractère (distance d'édition sur longueur de la ligne). Une ligne dont le taux dépasse 50 % est
  **manquante**. Compté à part : les lignes avec une erreur sur un chiffre, `€` ou `%` (**erreurs graves**).
- **O ordre** : la place, dans le texte rendu, des lignes retrouvées ; lignes à déplacer pour retrouver l'ordre de
  Stéphane (lignes moins la plus longue suite déjà dans l'ordre), rapportées au nombre de lignes retrouvées.
- **G grille** : tableaux trouvés sur tableaux de la page ; faux tableaux ; pour chaque tableau trouvé, **GriTS-Top**
  (grille seule, de 0 à 1), par l'implémentation de référence (dépôt `table-transformer` de Microsoft, `grits.py`),
  vérifiée avant la mesure sur 3 grilles écrites à la main.
- **C contenu des cases** : une case de référence est **juste** si l'outil rend une case de même texte dont la rangée
  commence par le même en-tête de rangée et la colonne par le même en-tête de colonne. Cette règle ne punit pas un
  simple décalage de la grille (défaut reconnu par la thèse) et dit ce qui compte : le bon plafond pour la bonne
  garantie et la bonne formule.
- **T titres** : titres de la référence rendus **comme titres** par l'outil (rappel) ; textes rendus comme titres qui
  n'en sont pas ; niveau juste, si l'outil donne des niveaux. Un outil qui ne rend aucun titre échoue à T.
- **Durée** par page, un outil à la fois, jamais deux modèles en même temps sur la carte graphique.
- **Coût** par page : 0 pour un outil local (durée de carte graphique notée à part) ; tarif public × pages pour un outil
  payant.
- **Stabilité** : chaque outil passe deux fois sur 3 pages ; les différences sont comptées.
- **Un échec compte** : une page où l'outil ne rend rien compte toutes ses lignes manquantes, tous ses tableaux non
  trouvés et ses titres manqués. Aucune page n'est écartée des chiffres (contrairement à la thèse, qui retire des
  moyennes les documents sans sortie).
- **Deux sortes d'échec, comptées et rendues à part** (les causes diffèrent) : **rien rendu** (l'outil ne rend rien
  pour la page, le tableau, la ligne ou le titre : il n'a pas vu) et **mal rendu** (il rend quelque chose de faux :
  lettres fausses, ligne déplacée, grille ou case fausse, titre au mauvais niveau). Chaque mesure (L, O, G, C, T) donne
  les deux comptes, en plus de son chiffre d'ensemble.

## Seuils : un outil est acceptable pour un niveau si, sur ses pages de ce niveau (décidés par Stéphane)
- L : taux d'erreur par caractère au plus **1 %** (calculé caractère par caractère sur les 48 lignes d'un niveau) ;
  **aucune ligne manquante, aucune erreur grave** (chiffre, `€`, `%` : tolérance zéro sur l'argent) ; 2 % pour N5
  quand il sera mesuré ;
- O : au plus **2 %** de lignes à déplacer ;
- G : **tous les tableaux trouvés**, au plus 1 faux tableau ; et pour chaque tableau, les **deux** conditions :
  - **même nombre de rangées et de colonnes** que la grille vraie (positions de la grille, cases fusionnées
    comprises), exactement : une rangée ou une colonne perdue ou ajoutée échoue toujours, quelle que soit la taille
    du tableau (décision de Stéphane, 5 déc. 2026, après la vérification ci-dessous) ;
  - GriTS-Top **au moins 0,95** (assoupli, décision de Stéphane : une case fusionnée ratée sans effet sur les valeurs
    ne doit pas recaler un outil, puisque C mesure ce qui compte).

  **Vérification du seuil, faite avant le tirage** (`grits_essai.py`, grilles inventées, sans texte de CG ; grille
  vraie de 5 × 6 avec deux cases fusionnées) : copie exacte 1,000 ; une case d'en-tête sur 2 colonnes rendue en 2
  cases 0,967 (passe) ; deux rangées confondues en une 0,889 (échoue) ; une case sur 2 rangées rendue une rangée trop
  haut 0,944 (échoue, de justesse). Les 3 essais prévus sont conformes ; 0,95 est gardé. **Limite constatée** : le
  score dépend de la taille du tableau. À 15 rangées, deux rangées confondues donnent 0,966 et passeraient le seuil
  seul : c'est la raison de la règle de compte. Elle ne rattrape pas une case fusionnée décalée dans un grand
  tableau (0,972 à 10 rangées), et une case d'en-tête ratée sur 3 colonnes ou plus échoue dans un petit (0,933).
  GriTS-Top ne voit que la forme de la grille : un contenu glissé d'une rangée à l'autre relève de C ;
- C : **toutes les cases justes** (tolérance zéro sur l'argent : une case fausse, c'est citer le plafond d'une autre
  garantie) ;
- T : **tous les titres de niveau 1 et 2 trouvés** ; au plus 1 faux titre par page.
Chaque seuil est rendu séparément, par niveau : un outil peut être acceptable en N1 et pas en N4.

## Outils mesurés (figés avant le tirage, aucun réglage pendant)
- **M1 PyMuPDF** et **M2 PaddleOCR-VL**, comme en version 2 (M1 sur les pages natives seulement). M1 brut ne rend pas
  de titres : **T échoue d'office** pour M1 et M1-max (décision de Stéphane). La règle des titres va dans M3.
- **M1-max**, variante figée de M1 : la règle de la thèse (3.5.1). `find_tables()` est essayé avec les trois
  stratégies, dans l'ordre `lines`, `lines_strict`, `text` ; pour chaque page, on garde celle qui rend le plus de
  tableaux ayant au moins une rangée de données non vide (à égalité, la première) ; `snap_tolerance` et
  `join_tolerance` à 5,0 points, `edge_min_length` à 3,0 points. Risque connu d'avance : cette règle favorise les faux
  tableaux (S3 en a déjà relevé : le sommaire de A-3, les encadrés de E-24) ; c'est ce que la mesure dira.
- **Mistral OCR** : seulement après une estimation du coût et l'accord de Stéphane.
- **M3, la chaîne d'outils** : écrite et validée **avant le tirage** (décision de Stéphane), puis figée. Elle
  reprendra au moins : la première passe de la décision 28 (natif ou à reconnaître) ; « une seule colonne, ce n'est
  pas un tableau » ; « un titre ou une rangée d'en-tête collé à un tableau en fait partie » ; une **règle des titres**
  fondée sur la taille et la graisse de la police (la reconstruction du plan, chez Shi). Sa description complète est
  dans `m3.md` (version 1, validée le 5 déc. 2026) : règles R1 à R4, titres par le sommaire natif, puis le
  numéro, puis le style ; valeurs choisies sans essai ; trace de provenance par bloc ; mise au point sur les 25
  pages déjà vues, bogues seulement. **Gelée le 5 déc. 2026** : `m3.py`, SHA-256
  `d2a86470db6bbbb6e292a7f14cbafefa8c6bf6dac85c9343350f6b66ed5a43f8` ;
  avant de lancer M3 sur les pages tirées, on vérifie que l'empreinte est la même. Elle est mesurée à part des
  outils bruts.
  C'est la partie que la thèse laisse de côté : elle mesure chaque outil seul, sans chaîne d'outils (3.1), et cite une
  chaîne « outils gratuits d'abord, modèle plus lourd ensuite » comme travail futur (5.6). La chaîne de la décision 28
  (première passe, puis reconnaissance des pages signalées) en est une ; la mesurer avec les mêmes règles que les
  outils seuls est l'apport de cette mesure.

## Compte rendu (dans `docs/METRIQUES.md`, avec l'accord de Stéphane)
Un tableau outil × niveau pour L, O, G, C, T ; durée et coût par page ; les échecs page par page avec leur cause
(cherchée après le calcul, sans changer les chiffres) ; les limites.

## Si un seuil échoue
L'échec est noté tel quel avant toute correction. Un outil corrigé d'après ces pages ne pourra pas être vérifié sur
elles.

## Limites connues
- 6 pages par niveau : assez pour voir si un outil casse, pas pour classer finement des outils proches.
- Une seule personne annote (Stéphane), sans second avis.
- Les lignes sont tirées par points : le texte entre les lignes tirées n'est pas mesuré.
- N5 non testé : il dépend de nouvelles CG scannées.

## Ce qu'on affiche
Des comptes, des taux et des numéros de page, jamais le texte des CG. La page d'annotation reste locale et n'est pas
publiée.
