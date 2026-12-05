# Mesure de la structure des pages (première passe, décision 28)

Version 2, écrite avant de mesurer (2026-12-04). À valider par Stéphane avant tout tirage et tout calcul.

## Ce qu'on veut savoir
Quelle méthode découpe le mieux les blocs d'une page, les range dans le bon ordre, leur donne le bon type (texte,
image, tableau) et la bonne zone (en-tête, corps, pied), et **lit les tableaux case par case, chaque case à sa place**.

## Ce qui est clos
La source de chaque bloc (natif ou à reconnaître, règles P1 à P4) a été mesurée à part : parties 1 et 1 bis de la
version 1 (3 déc.), puis la série H, I, J (4 déc.). Résultats et causes dans `docs/METRIQUES.md` ; P3 est retiré
(`bdd/SCHEMA.md`, décision 28). Cette mesure ne juge pas la source.

## Méthodes comparées (figées avant la mesure, aucun réglage pendant)
- **M1, PyMuPDF** (pages natives seulement) :
  - blocs de `get_text("dict")` (texte ou image) ;
  - tableaux par `find_tables()` (réglages par défaut), avec leurs cases ; un bloc de texte dont le centre tombe dans
    un tableau trouvé est remplacé par ce tableau ;
  - zone : en-tête ou pied si le bloc est dans les 8 % du haut ou du bas de la page **et** si son texte, sans les
    chiffres, revient sur au moins 40 % des pages du PDF (règle de l'ancien code `chargement.py`) ; sinon corps ;
  - ordre de lecture : celui de PyMuPDF.
- **M2, PaddleOCR-VL** (pages natives dessinées en image, et pages scannées) :
  - blocs, étiquettes et ordre de lecture de `parsing_res_list`, image à 200 dpi (réglage retenu) ;
  - étiquettes ramenées aux nôtres : `header` → en-tête ; `footer`, `number` → pied ; `table` → tableau ;
    `image`, `chart` → image ; les autres → texte, corps ;
  - les cases d'un tableau : celles du HTML que rend VL (`<td>`, `<th>`, avec leurs fusions).

## Pages (tirage à graine fixe 20261204, fait une seule fois, numéros seulement montrés)
- **Pages natives au hasard : 12.** 2 pages par PDF parmi A, B, D, E, F, G, tirées parmi les pages natives d'au moins
  50 mots. Exclues : les 30 pages du choix des réglages (`tirage_pages.json`). La structure n'a jamais été mesurée sur
  E, F, G.
- **Pages avec tableaux : 6.** Tirées parmi les pages où Stéphane a vu un tableau mal ordonné lors du jugement à
  l'aveugle de H, I, J (`data/lecture/verite-blocs-hij.prive.json`) : 3 de H, 2 de I, 1 de J (J n'en a qu'une). Ces
  pages sont choisies d'après la vérité, **pas d'après ce que voient les méthodes** : un tableau que les deux méthodes
  manquent peut être tiré.
- **Pages scannées : 7**, les pages 4, 6, 7, 8, 31, 36, 53 de C, M2 seulement. Elles ont servi à mesurer le texte,
  jamais la structure.
- **Total : 25 pages** ; 18 jugées deux fois (M1 et M2), 7 une fois. Environ 2 h 30 de relecture, faisable en
  plusieurs fois.

## Annotation
- Une page locale (`data/lecture/structure.prive.html`, non versionnée) : la page du PDF, avec les blocs d'une méthode
  dessinés et numérotés dans l'ordre de lecture.
- **À l'aveugle** : pour une page native, les deux méthodes sont montrées l'une après l'autre, dans un ordre tiré au
  hasard (même graine), sans leur nom ; aucun compte n'est affiché. Les pages sont présentées dans un ordre tiré au
  hasard, sans dire pourquoi elles ont été tirées.
- **Aucune réponse cochée au départ.** Les choix sont gardés dans le navigateur.
- Pour chaque bloc, Stéphane dit :
  - **découpe** : juste / coupé (un paragraphe en plusieurs blocs) / fusionné (plusieurs paragraphes dans un bloc) ;
    si fusionné, **grave** ou non (deux colonnes, ou deux articles différents, dans le même bloc) ;
  - **type** juste, ou le bon type ; **zone** juste, ou la bonne zone.
- Pour chaque tableau trouvé par la méthode, la grille extraite est montrée à côté de l'image du tableau ; Stéphane
  dit : **grille juste** / **cases mal placées** (une case dans une autre rangée ou une autre colonne, deux cases
  fusionnées à tort, une case coupée en deux) / **tableau coupé** (une partie du tableau hors de la grille).
- Pour chaque page, il dit :
  - l'**ordre de lecture** du corps, s'il est faux (le bon ordre des numéros) ;
  - le **texte oublié** : une partie de la page qu'aucun bloc ne couvre ;
  - les **tableaux de la page**, en cliquant sur chacun (pour compter ceux qui sont manqués ou lus comme du texte).
- Est un **tableau** : un contenu rangé en rangées et colonnes, où la place d'une case dit à quoi elle se rapporte
  (une garantie et son plafond). Une liste à puces sur deux colonnes n'en est pas un.
- La référence est exportée dans `data/lecture/verite-structure.prive.json`.

## Mesures (par méthode, sur les pages qu'elle a lues)
- **S1 découpe** : part des blocs « juste » ; nombre de fusions graves.
- **S2 ordre** : blocs du corps à déplacer pour retrouver le bon ordre (blocs du corps moins la plus longue suite déjà
  dans le bon ordre), rapportés au nombre de blocs du corps.
- **S3 tableaux trouvés** : tableaux trouvés sur tableaux de la page ; blocs pris à tort pour un tableau.
- **S4 zones** : texte du corps rangé en en-tête ou pied (du texte perdu pour la lecture) ; en-têtes et pieds laissés
  dans le corps (du texte parasite).
- **S5 oublis** : pages avec du texte qu'aucun bloc ne couvre.
- **S6 durée** par page, une méthode à la fois (jamais deux modèles en même temps sur la carte graphique).
- **S7 grille** : tableaux trouvés dont la grille est juste, sur tableaux trouvés.

## Seuils : une méthode est acceptable si, sur ses pages
- S1 : au moins 95 % de blocs justes, et **aucune fusion grave** ;
- S2 : au plus 2 % de blocs du corps mal placés ;
- S3 : **tous les tableaux trouvés**, au plus 1 faux tableau en tout ;
- S4 : **aucun texte du corps** rangé en en-tête ou pied ; au plus 5 % des en-têtes et pieds laissés dans le corps ;
- S5 : **aucun texte oublié** ;
- S7 : **aucune case mal placée, aucun tableau coupé** (une case déplacée, c'est citer le plafond d'une autre
  garantie).

## Règle de décision (écrite avant de mesurer)
- **Pages natives** : M1 si elle est acceptable (gratuite, immédiate) ; sinon M2 si elle est acceptable (la structure
  est alors lue sur l'image, 46 s par page à l'ingestion, une fois par an) ; sinon aucune des deux.
- **Pages scannées** : M2 si elle est acceptable ; sinon le découpage des pages scannées reste une question ouverte
  (Mistral OCR n'est pas mesuré ici : il demanderait une estimation du coût et l'accord de Stéphane).
- **Aucune méthode acceptable** : on regarde les causes. Une combinaison (par exemple les blocs de M1 et les tableaux
  de M2) est une nouvelle méthode, à mesurer sur de nouvelles pages, pas sur celles-ci.
- Chaque seuil est rendu séparément : une méthode peut échouer sur les tableaux seulement, et cela se dit tel quel.

## Si un seuil échoue
L'échec est noté tel quel dans `docs/METRIQUES.md`, avant toute correction. Une méthode corrigée d'après ces 25 pages
ne pourra pas être vérifiée sur elles.

## Limite connue
S3 et S7 reposent sur les 6 pages de tableaux, plus ceux des 12 pages tirées au hasard : assez pour voir si une
méthode casse les tableaux, pas pour prouver qu'elle ne les casse jamais. Les pages de tableaux viennent de H, I, J
seulement.

## Ce qu'on affiche
Des comptes, des pourcentages et des numéros de page, jamais le texte des CG. La page d'annotation reste locale et
n'est pas publiée. Aucun appel payant.
