# M3 : journal de la mise au point (5 déc. 2026)

Mise au point de `m3.py` sur les 25 pages déjà vues de la mesure de structure (`2026-12-04-structure`), à partir de
la sortie de M2 de cette mesure (`data/essais/2026-12-04-structure/structure/m2.json`). Règle (m3.md) : **seuls les
bogues sont corrigés** ; aucune valeur ni règle n'est touchée ; aucun chiffre de qualité n'en est tiré. Sortie :
`data/essais/2026-12-05-extraction-v3/m3_mise_au_point.json` (privée).

Lancement : `python m3.py data/contrats data/essais/2026-12-04-structure/structure/m2.json sortie.json`, dans
l'environnement des essais (PyMuPDF) ; environ 6 s pour les 25 pages.

## Bogues corrigés

| N° | Quoi | Où vu | Correction |
|---|---|---|---|
| 1 | Une ligne du PDF était donnée d'un bloc à un seul bloc de M2 ; or le numéro de page est souvent sur la même ligne du PDF que le reste du pied : il partait dans le bloc du pied, et le bloc « numéro » restait sans texte natif | I-10, I-24, H-12, H-57, H-59 (numéros de page) | Les lignes sont partagées **morceau par morceau** (spans de PyMuPDF) : chaque morceau va au bloc qui contient son centre ; les morceaux d'une même ligne allant au même bloc restent ensemble |
| 2 | Le titre de figure de M2 (`figure_title`) n'était pas compté comme un titre, alors que M2 le range parmi ses titres : R3 ne pouvait pas le voir | F-70 | `figure_title` rejoint `paragraph_title` et `doc_title` |
| 3 | Les logos d'en-tête et de pied de M2 (`header_image`, `footer_image`) restaient des blocs de texte vides | C-4, C-53 | Ce sont des images (zone en-tête ou pied) |
| 4 | La source de chaque case (natif ou M2) était gardée dans une liste à part, qui se décalait quand R2 ou R3 ajoutaient une rangée | I-10 (R2) | La source et la ressemblance sont écrites **dans la case** elle-même |

## Précisions d'écriture (choix faits en écrivant le script, à valider avec m3.md avant le gel)
m3.md ne les fixait pas ; elles ont été écrites avant de regarder les résultats, et n'ont pas été changées ensuite.
- **Passage natif** (étape 3, tableaux) : une ligne du PDF, ou 2 ou 3 lignes qui se suivent dans un même bloc du PDF
  (une case peut tenir sur plusieurs lignes). Ressemblance : `difflib.SequenceMatcher`, espaces réduits.
- **Hauteur de ligne** : la médiane des lignes natives de la page ; sur une page sans texte natif, celle des blocs de
  texte de M2 divisée par leur nombre de lignes.
- **« Collé »** compte aussi deux cadres qui se chevauchent un peu (le haut du second dans le premier).
- **Ordre des lignes dans un bloc** : deux lignes dont les centres sont à moins d'une demi-ligne sont sur la même
  rangée, rangées de gauche à droite.
- **Un cadre d'image de M2 ne couvre pas le texte natif** : un morceau natif dont le centre n'est que dans une image
  de M2 est « sans bloc », et R4 le reprend (aucun texte perdu).
- **R4** : les morceaux sans bloc sont regroupés par bloc du PDF (un bloc nouveau par bloc du PDF, pas par ligne) ;
  sans bloc au-dessus dans la colonne, le nouveau bloc va avant le premier bloc de sa colonne.
- **Étape 5** : tailles comparées au dixième de point ; « gras » = drapeau gras de la police ou « bold » dans son
  nom ; un numéro de titre est un nombre en tête (« 3 », « 3.1 », « 3.1.2 », avec ou sans point final) suivi d'une
  espace ; seuls les blocs de la zone « corps » peuvent être des titres.
- **Signets** : texte comparé après normalisation NFKC, espaces réduits, casse ignorée, sur la même page.
- **P1 dans M3** : un bloc sans aucun morceau natif, dont le centre est dans une image de la page, est noté
  « reconnaissance (P1) » ; sans image, « M2 (aucune ligne native) ». M2 a déjà lu toute la page : P1 et P4 ne
  lancent pas d'autre outil, ils disent d'où vient le texte gardé.

## Constats sans correction (ce ne sont pas des bogues : la règle fait ce qu'elle dit)
Notés pour la recherche des causes après la mesure ; rien n'est changé.
- **Titres à la taille du corps, sans gras repérable** : sur B-50 et A-42, les titres de M2 sont écrits à la taille
  du corps, sans drapeau gras (A : police « CIDFont » dont le nom ne dit pas la graisse). L'étape 5 les rend comme
  texte.
- **R3 ne joue pas sur F-70** : le titre de figure fait moins de 90 % de la largeur du tableau ; il reste un titre.
- **R4 sur H-12, en haut de page** : M2 a pris pour une image quelques caractères natifs écrits plus gros au milieu
  du premier titre, et a laissé de côté une courte ligne juste dessous ; R4 en fait un bloc de texte, placé en tête de
  sa colonne (avant le titre). Rien n'est perdu, mais l'ordre et le découpage de ce haut de page seront faux.
