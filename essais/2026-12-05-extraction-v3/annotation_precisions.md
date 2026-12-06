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
