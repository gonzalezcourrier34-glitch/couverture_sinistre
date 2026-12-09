# Précisions d'annotation (vérité v3)

Décidées par Stéphane le 6 déc. 2026, **avant d'annoter la première page**, après avoir vu l'affichage des repères
sur F-59. Elles précisent la partie « Annotation » des critères v3 (`criteres_extraction_v3.md`, figés) sans la
changer, et valent pour les 21 pages. Elles sont rappelées dans l'aide de la page d'annotation (`annotation.py`).

Déjà validées avec la page d'annotation (même jour) : un repère sans aucune ligne au-dessous dans sa colonne est
« marge » (retiré) ; corrections permises jusqu'à « page finie », puis verrouillage, avec un historique daté ;
contrôle de forme avant « finie ».

1. **Repère entre deux colonnes** (dans l'espace blanc qui les sépare) : **« marge »**, retiré, comme un repère hors
   de tout texte. Les critères disent « la plus proche au-dessous, dans la même colonne » sans dire de quelle colonne
   il s'agit quand le point n'est dans aucune.
2. **Repère dans l'en-tête ou le pied de page** : la ligne d'en-tête ou de pied visée est **gardée** comme une ligne
   ordinaire (les critères ne retirent pas les en-têtes ; un outil doit aussi les lire). Dans l'ordre de lecture, elle
   est placée là où Stéphane la lit (en général en premier pour un en-tête, en dernier pour un pied).
3. **Repère juste hors du texte d'une colonne** (à hauteur d'une ligne, mais avant son premier caractère ou après la
   fin de la colonne) : **« marge »**, retiré. Une colonne s'étend du premier caractère de ses lignes à la fin de sa
   ligne la plus longue (ou au bord de son cadre, s'il en a un) ; un point en dehors ne vise aucune ligne. Décidé sur
   F-59 (repère 4), avant d'y répondre.
4. **Titre de partie répété dans l'en-tête de chaque page** (en-tête courant) : **pas un titre de la page**. Il compte
   comme ligne si un repère tombe dessus (précision 2). Le titre de la partie est un vrai titre sur la page où la
   partie commence. Décidé sur F-59, avant d'y répondre.
5. **Quelle ligne est « sous le point »** (lecture de la règle des critères, pas une règle nouvelle) : on regarde le
   **point**, pas le cadre. Si le point est dans la hauteur des lettres d'une ligne (du haut des majuscules au bas des
   lettres), c'est cette ligne ; s'il est dans l'espace blanc entre deux lignes, c'est la ligne d'en dessous (« la
   plus proche au-dessous »). En cas de doute, l'image en taille réelle (150 dpi) tranche. Écrite pendant
   l'annotation, à la demande de Stéphane, après un repère tombé au bas des lettres d'une ligne (rattaché à cette
   ligne).
6. **Numéros de clause dans la marge gauche** (« 4.1.3.1.12 », imprimés à gauche du texte) : ils **font partie de leur
   ligne**, recopiés avec elle. La colonne commence au début des numéros : un point dans cette zone n'est pas
   « marge » ; il suit les règles habituelles (la ligne sous le point, sinon la plus proche au-dessous qui passe à sa
   verticale). Décidé pendant l'annotation, avant de répondre au repère concerné.
7. **Deux repères sur la même ligne** : le repère de **plus petit numéro garde la ligne** ; l'autre est retiré, avec
   la réponse « doublon » et le numéro du repère qui garde la ligne (sinon la ligne compterait deux fois dans L et
   O). La page d'annotation a un quatrième choix, « doublon », contrôlé avant « finie ». Décidé pendant
   l'annotation, avant de répondre aux repères concernés.
8. **Un numéro ne fait pas un titre.** Une ligne numérotée qui est une phrase (une clause, comme « 4.1.3.1.6 En ce
   qui concerne les déplacements, la Compagnie ne couvre pas… », ou un élément d'énumération, comme
   « 4.1.3.1.6.1 par l'Assuré, de véhicules aériens… ») **n'est pas un titre**, même en gras. Un titre **nomme une
   partie** : il est court et n'est pas une phrase. Son niveau suit le sens : 1 chapitre, 2 article ou garantie,
   3 sous-partie (critères v3), jamais la profondeur du numéro. Décision de Stéphane pendant l'annotation ; elle
   remplace une première version (« toute ligne numérotée est un titre de niveau 2 »), écrite le même jour, jamais
   commitée et jamais appliquée à une page : une page de clauses numérotées a montré que ces lignes sont du texte de
   contrat, pas des titres.
9. **Puce, icône ou pictogramme en début de ligne** : ils **font partie de la ligne** (comme les numéros de clause,
   précision 6). Un point posé dessus vise cette ligne. On ne recopie que le texte (une puce ou une icône n'a pas de
   lettres). Décidé pendant l'annotation, avant de répondre au repère concerné (un point sur la croix d'un bandeau
   « Ce qui est exclu : »).
10. **« La plus proche au-dessous »** (lecture de la règle des critères, appliquée depuis la première page) : c'est
    la **première ligne en dessous qui passe à la verticale du point** ; s'il n'y en a aucune jusqu'au bas de la
    colonne : « marge ».
11. **Bandeaux** : un bandeau d'avertissement (« Attention », « À noter », « Bon à savoir »…) **n'est pas un titre** :
    il ne nomme aucune partie. Un bandeau qui nomme ce que contient la partie (« Ce qui est garanti », « Ce qui est
    exclu ») **en est un** (comme sur F-59). Décidé pendant l'annotation, avant de répondre à la page concernée.
12. **Niveau des titres en dessous d'un article ou d'une garantie** : **niveau 3**, quelle que soit la profondeur
    (sous-partie, sous-partie d'une sous-partie…) ; les critères n'ont pas de niveau 4. Décidé pendant l'annotation
    (titres « Les biens usuels », « Les objets de valeur », sous-parties d'une sous-partie).
13. **Compter la grille d'un tableau** : on compte la **grille la plus fine**, comme si aucune case n'était
    fusionnée ; les fusions se saisissent ensuite. Rangées : le nombre de cases empilées dans la colonne qui en a le
    plus ; colonnes : le nombre de cases côte à côte dans la rangée qui en a le plus. Les **en-têtes** (rangée
    d'en-tête, colonne d'en-têtes de rangée), une **rangée-titre** en haut du tableau dans son cadre, et les **cases
    vides** comptent. **Seul un trait** (ou un alignement net avec les cases voisines) sépare deux rangées : un texte
    sur plusieurs lignes, des puces, ou un « ou » dans une case ne font pas de nouvelle rangée. Une case tirée au
    sort qui est vide se note avec « case vide » cochée (case à cocher de la page, contrôlée avant « finie »), pour
    distinguer une vraie case vide d'un oubli. Décidé pendant l'annotation, avant de répondre aux tableaux concernés.
14. **En-têtes d'une case tirée** (lecture de la mesure C) :
    - **en-tête de rangée** = la case de la **colonne 1** dans la rangée de la case (si elle est fusionnée sur
      plusieurs rangées, c'est elle) ; pour une case de la colonne 1, c'est son propre texte ;
    - **en-tête de colonne** = la **case d'en-tête la plus basse au-dessus** de la case **qui ne couvre que cette
      colonne** (correction du même jour, voir plus bas), sinon la plus basse ; d'ordinaire, celle de la
      dernière rangée d'en-tête avant les données (les rangées d'en-tête sont celles du haut, reconnues à leur style ;
      une case d'en-tête fusionnée sur plusieurs rangées d'en-tête compte) ; pour une case d'en-tête, c'est son propre
      texte. Ainsi une rangée-titre fusionnée sur toute la largeur (« Limites spécifiques… ») n'est l'en-tête d'aucune
      colonne, et deux colonnes sous un même en-tête fusionné (« Formule » au-dessus de « Essentielle » et « Confort »)
      se distinguent ;
    - la case en haut à gauche, si elle est vide, donne un **en-tête vide** ;
    - une **rangée-titre** en haut d'un tableau compte dans la grille (précision 13) mais **n'est pas un titre de la
      page** (elle nomme le tableau, pas une partie du contrat).
    Décidé pendant l'annotation, avant de répondre aux tableaux concernés.
    **Correction de 14** (même jour, validée par Stéphane, avant de répondre au tableau concerné) : un tableau à deux
    rangées d'en-tête dont la plus basse est fusionnée sur plusieurs colonnes (« Formule Économique / Équilibrée /
    Confort » au-dessus de « Résidence principale (RP) ou Résidence secondaire (RS) », sur les trois) aurait donné le
    même en-tête à trois colonnes. D'où : la case d'en-tête la plus basse **qui ne couvre que cette colonne** ; s'il
    n'y en a aucune, la plus basse. Les **rangées intercalaires** d'un tableau (fusionnées sur toute la largeur,
    comme « Options ») sont des rangées de la grille, pas des titres de la page ; pour une case de ces rangées,
    l'en-tête de rangée est son propre texte. D-21 et F-71, finies avant 13, 14 et cette correction, sont à relire
    par Stéphane.
14 bis. **En-têtes de rangée imbriqués** (9 déc. 2026, après le verrou, avant tout passage d'outil ; décision de
    Stéphane, dans l'erratum 1 ci-dessous ; remplace, pour l'en-tête de rangée, « la case de la colonne 1 » de la
    précision 14). Les **colonnes d'en-tête** sont celles de gauche, reconnues à leur style (fond, gras), comme les
    rangées d'en-tête. L'en-tête de rangée d'une case est **la case d'en-tête la plus proche à sa gauche** (dans la
    colonne d'en-tête la plus à droite) **qui ne couvre que cette rangée**, sinon la plus proche ; pour une case
    d'en-tête, son propre texte. C'est le pendant de la règle des colonnes (14 corrigée). Exemple (D-21) : colonnes 1
    (fond gris) et 2 (gras) d'en-tête ; une case sous « Assistance au relogement temporaire » (colonne 2, fusionnée)
    a cet en-tête-là, pas celui de la colonne 1. Pour l'outil (mesure C), l'en-tête de rangée est juste s'il est dans
    une case de la même rangée, à gauche de la case ou sur elle (pendant de « au-dessus » pour les colonnes).
15. **Symboles dans une case** (coche, rectangle…) : un symbole se note par **un mot entre crochets**, toujours le
    même : `[coche]` pour ✔, `[rectangle]` pour le petit rectangle (« non compris ») ; tout nouveau symbole reçoit
    son mot la première fois qu'il est vu, ajouté ici. Le texte qui l'accompagne suit tel quel (`[coche] si RP`).
    Une case qui ne contient qu'un symbole n'est pas une case vide. **Avant de lancer les outils**, un fichier
    listera les écritures acceptées pour chaque symbole (par exemple `[coche]` = ✔, ✓, √), dont la mesure C se
    servira ; un outil qui ne rend rien à la place d'un symbole a faux. Décidé pendant l'annotation, avant de
    répondre au tableau concerné.
    Symboles vus : `[coche]` (✔), `[rectangle]` (petit rectangle creux, « non compris »), `[rond]` (●),
    `[triangle]` (▲), `[barre]` (▬, barre épaisse pleine, distincte du petit rectangle creux) ; nommés par
    leur forme, pas par leur sens (le sens est donné par la légende de la page, qui est du texte).
16. **Rouvrir une page finie** : permis **seulement tant qu'aucun outil n'a été lancé** sur les 21 pages, pour mettre
    une page en conformité avec une précision décidée après qu'elle a été finie. Bouton « Rouvrir » sur la page
    finie, **raison obligatoire**, inscrite avec l'heure dans l'historique de la page (action « rouverte ») ; la page
    repasse « en cours », puis « finie » après correction et contrôle. Avant le premier passage d'un outil, la vérité
    reçoit un verrou définitif (`"verrou_definitif"` dans le fichier de vérité) : le serveur refuse alors toute
    réouverture. But du verrou d'origine, inchangé : ne jamais retoucher la vérité après avoir vu une sortie d'outil.
    Décidé par Stéphane pendant l'annotation, aucun outil n'ayant tourné.
17. **Un tableau ou plusieurs ?** Un tableau dont les colonnes continuent, aux mêmes places, sous **une seule rangée
    d'en-tête** est **un seul tableau**, même coupé par des intitulés. Ces intitulés sont des **rangées** :
    intercalaires (fusionnées sur la largeur), ou rangées de données s'ils ont des valeurs dans les colonnes ; ce ne
    sont pas des titres de la page (précision 14). Une légende sous le tableau (« ● Compris… ») est hors du tableau :
    des lignes de texte. Décidé pendant l'annotation, avant de répondre à la page concernée (G-5).
18. **Tableau sans rangée d'en-tête** (la 1ʳᵉ rangée contient déjà des données, comme un sommaire en tableau) :
    l'en-tête de colonne d'une case tirée est **vide** ; l'en-tête de rangée reste la case de la colonne 1 de sa
    rangée (précision 14). Un encadré placé dans une case, sans trait qui l'en sépare, fait partie du texte de cette
    case. Décidé pendant l'annotation, avant de répondre à la page concernée.
    **En-tête vide coché** (ajout du même jour, à la demande de Stéphane) : comme « case vide » pour le texte, chaque
    case tirée a deux cases à cocher, « en-tête de rangée vide » et « en-tête de colonne vide », contrôlées avant
    « finie » (un en-tête vide doit être coché, un en-tête coché doit être vide), pour distinguer un vrai en-tête vide
    (précision 18 ; case en haut à gauche vide, précision 14) d'un oubli.

## Pages calées avec Claude (transparence)
Les critères veulent une vérité écrite par Stéphane seul. Sur les pages ci-dessous, à sa demande, Claude a donné
**le classement selon les règles** (quel élément est un titre, à quel niveau ; quelle ligne vise un repère), sans
jamais recopier de texte ; Stéphane a recopié lui-même et gardé la décision. À rendre comme limite dans le compte
rendu (ces pages ne sont pas « sans aucun avis extérieur »).
- **F-59** : statut de chaque repère (ligne, marge) et ligne visée, désignée par sa place ; pas les titres.
- **A-25** : classement des titres et de leurs niveaux (« 2.2 » niveau 2 ; « 2.2.1 », sous-titres sans numéro et
  au-dessous niveau 3 ; bandeau « Attention » pas un titre) ; ligne visée par les repères 4 et 5.
- **D-21** (tableau d'assistance) : façon de compter la grille, fusions visibles, en-têtes de rangée et de colonne,
  statut des repères 2, 3, 5, 6, 7 et 8 ; rouverte le 7 déc. 2026 pour mise en conformité avec 14 corrigée.
- **F-71** (tableaux à rangée-titre générique) : grille, en-têtes d'une case tirée selon 14 corrigée, statut des
  repères 4 et 5 ; rouverte le 7 déc. 2026 pour mise en conformité ; tableau 2 sans en-tête propre à une colonne
  (l'en-tête générique vaut pour les deux, confirmé par Stéphane).
- **F-13** (tableau des formules) : symboles (précision 15), en-têtes de colonne sous un en-tête fusionné, rangées
  intercalaires, statut des repères 1, 2, 3 et 8.
- **G-5** (tableau des formules sur toute la page) : nombre de tableaux (un seul), intitulés rouges = rangées et non
  titres, seul titre de la page, nombre de colonnes (5), symboles `[rond]`, `[triangle]`, `[barre]` ; pas le compte
  des rangées.
- **J-15** (paragraphe « Déménagement ») : trois repères dont le point tombe dans le blanc entre deux lignes, rattachés
  à la ligne d'en dessous (précision 5) ; le plus petit numéro la garde, les deux autres « doublon » (précision 7).
- **J-4** (sommaire en tableau) : tableau sans rangée d'en-tête (précision 18), encadré dans une case, intitulés du
  sommaire = cases et non titres, en-tête courant pas un titre (à juger par Stéphane), statut des repères 1, 3, 5, 6
  et 8. Claude avait d'abord placé 3 et 6 « dans un tableau » ; vus en taille réelle par Stéphane, leurs points sont
  à droite du bord du tableau (fin des traits) : « marge » (précision 3).
- Autres pages : avis ponctuels sur un repère ou un titre montré par Stéphane (captures d'écran), chaque fois
  transformé en précision générale ci-dessus (3 à 18).

## Erratum 1 (9 déc. 2026, après le verrou, avant tout passage d'outil)
**Ce qui a été trouvé.** L'essai du calcul (`calcul_v3_essai.py`, qui fabrique une sortie parfaite à partir de la
vérité) a buté sur **3 saisies contradictoires** : un même texte tapé deux fois, différemment.
- **F-13**, case (20,1) : son texte et son propre en-tête de rangée (identiques par la précision 14) différaient d'un
  « s » final ;
- **F-90**, tableau 1 : le texte de la case d'en-tête (2,2) et l'en-tête de colonne noté pour la case (3,2)
  différaient d'un « s » final ;
- **A-30**, tableau 1 : l'en-tête de colonne noté pour (4,2) commençait par « L », celui de (7,2) et (8,2) par « l ».
Avec la tolérance zéro de C, un outil parfait aurait échoué sur ces cases : N3 et N4 auraient échoué à C pour tous les
outils. Les autres textes presque identiques ont été vérifiés : vraies rangées différentes (A-11), ou espace finale
effacée par la normalisation (F-90, tableau 2).

**Décision de Stéphane (choix 1)**, d'après les images : F-13 **avec** le « s », F-90 **sans** le « s », A-30 « **L** »
majuscule.

**Trouvé ensuite par le même essai** (avant toute correction) :
- **en-têtes de rangée imbriqués** : D-21 a deux colonnes d'en-tête ; pour des cases sous la même case de la colonne
  1, Stéphane avait pris tantôt la colonne 1, tantôt la colonne 2. D'où la **précision 14 bis** (la case d'en-tête
  la plus proche à gauche), qui touche toutes les cases tirées des tableaux à plusieurs colonnes d'en-tête ;
- **doublons non marqués** : E-98 (repères 2 et 7) et B-74 (repères 1 et 7) ont deux repères au même texte ; ces
  pages ont été finies avant la précision 7 (choix « doublon »).

**Méthode (validée par Stéphane)** : un premier script de correction (3 saisies) a été écrit puis retiré sans avoir
touché la vraie vérité, la correction devenant trop large pour un script. Le verrou est **levé une fois** (l'ancien
est gardé dans la vérité et dans `verrou_verite_v3.json`) ; Stéphane rouvre les pages concernées dans la page
d'annotation, avec la raison « erratum 1 », et corrige lui-même : les en-têtes de rangée selon la 14 bis (10 pages à
tableaux), F-13, F-90 et A-30 selon ses choix, les doublons de E-98 et B-74 si c'est la même ligne. Puis contrôle de
forme, essai du calcul (la copie fidèle doit tout réussir), et **verrou reposé** avec les nouvelles empreintes.

**Fait** (2026-12-09 à 12:50) : verrou levé le 2026-12-09 à 12:31 ; pages rouvertes et corrigées par
Stéphane, chacune avec sa raison dans son historique : F-59, E-98, B-74, D-21, F-13, F-90, A-30, J-4. Contrôle : 21 pages finies, aucune
erreur de forme, plus aucune saisie contradictoire (les seules ressemblances restantes sont de vraies rangées
différentes de A-11) ; essai du calcul : la copie fidèle réussit tout (M1 : T échoue d'office), la copie abîmée
échoue là où on l'attend. Verrou reposé (empreintes dans `verrou_verite_v3.json`).

**Pourquoi c'est permis une fois.** Le verrou sert à empêcher toute retouche après avoir vu une sortie d'outil ; aucun
outil n'avait tourné. La règle de la précision 16 (« plus aucune réouverture ») est levée **une seule fois**, pour ces
seules saisies. Après le premier passage d'un outil, plus rien ne change, même une faute trouvée ensuite : elle sera
rendue comme une limite.
