# Mesure de l'extraction des pages, par niveau de difficulté (première passe, décision 28)

Version 3, **brouillon** (2026-12-05), écrit avant tout tirage et tout calcul. À valider par Stéphane. Inspirée de la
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
- **N5 : il n'existe plus de page scannée jamais vue.** Les 7 pages scannées du corpus (C) ont toutes servi. Trois
  possibilités, à trancher : (a) Stéphane fournit des CG scannées nouvelles (papier scanné, ou CG anciennes trouvées
  en ligne) ; (b) N5 est noté **non testé** ; (c) pas de « scan simulé » (page native dessinée en image) : il ne
  ressemble pas à un vrai scan, il est exclu.
- **Total visé** : 24 pages natives, plus 6 scannées si (a).

## Annotation (vérité de référence, sans brouillon)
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
  trouvés et ses titres manqués. Aucune page n'est écartée des chiffres (contrairement à la thèse).

## Seuils : un outil est acceptable pour un niveau si, sur ses pages de ce niveau (à discuter)
- L : taux d'erreur par caractère au plus **1 %** (N1 à N4) ou **2 %** (N5) ; **aucune ligne manquante, aucune
  erreur grave** ;
- O : au plus **2 %** de lignes à déplacer ;
- G : **tous les tableaux trouvés**, au plus 1 faux tableau ; GriTS-Top = **1** pour chaque tableau ;
- C : **toutes les cases justes** (une case fausse, c'est citer le plafond d'une autre garantie) ;
- T : **tous les titres de niveau 1 et 2 trouvés** ; au plus 1 faux titre par page.
Chaque seuil est rendu séparément, par niveau : un outil peut être acceptable en N1 et pas en N4.

## Outils mesurés (figés avant le tirage, aucun réglage pendant)
- **M1 PyMuPDF** et **M2 PaddleOCR-VL**, comme en version 2 (M1 sur les pages natives seulement). M1 ne rend pas de
  titres : T échoue d'office, sauf règle de titres écrite avant le tirage.
- **Mistral OCR** : seulement après une estimation du coût et l'accord de Stéphane.
- **M3, méthode combinée** : à écrire **avant le tirage** si on veut la mesurer ici (par exemple M2 avec les règles
  « une seule colonne, ce n'est pas un tableau » et « un titre ou une rangée d'en-tête collé à un tableau en fait
  partie ») ; sinon elle sera mesurée plus tard, sur d'autres pages. Elle est mesurée à part des outils bruts.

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
- N5 dépend de nouvelles CG scannées.

## Ce qu'on affiche
Des comptes, des taux et des numéros de page, jamais le texte des CG. La page d'annotation reste locale et n'est pas
publiée.
