from pathlib import Path

p = Path("bdd/SCHEMA.md")
t = p.read_text(encoding="utf-8")


def rep(old, new):
    global t
    assert t.count(old) == 1, old
    t = t.replace(old, new)


# --- bloc
rep('''Le texte d'un bloc `texte` est porté par la table `ligne`, celui d'un bloc `tableau` par la table `cellule`.

| Colonne''', '''Le texte d'un bloc `texte` est porté par la table `ligne`, celui d'un bloc `tableau` par la table `cellule`. Chaque bloc est lu par un seul outil, choisi par la première passe de la lecture (décision 28), et dit d'où vient son texte.

| Colonne''')
rep('''| `zone` | `text` | `corps` | `en_tete`, `corps` ou `pied`. |
''', '''| `zone` | `text` | `corps` | `en_tete`, `corps` ou `pied`. |
| `outil` | `text` | `pymupdf` | L'outil qui a lu le bloc, à la seconde passe. |
| `version_outil` | `text` | `1.26.5` | Sa version exacte. |
| `source_texte` | `text` | `natif` | D'où vient le texte du bloc : `natif`, `invisible` ou `reconnu` ; vide pour un bloc `image`. |
''')
rep('''- `zone` : obligatoire, `CHECK (zone IN ('en_tete', 'corps', 'pied'))`.
''', '''- `zone` : obligatoire, `CHECK (zone IN ('en_tete', 'corps', 'pied'))`.
- `outil`, `version_outil` : obligatoires, avec au moins un caractère visible.
- `source_texte` : facultatif ; s'il est rempli, `CHECK (source_texte IN ('natif', 'invisible', 'reconnu'))`.
- **Une image n'a pas de source de texte, tout autre bloc en a une** : `CHECK ((type_bloc = 'image') = (source_texte IS NULL))`.
- **Ajoutées par la migration 007** : `outil`, `version_outil` et `source_texte`. Les blocs enregistrés avant elle reçoivent l'outil et la version de leur lecture, et la source `natif` (rien pour une image) : jusque-là, seuls les PDF natifs étaient acceptés (décision 27).
''')
rep('''- **`CHECK` plutôt qu'un type énuméré** : ajouter une valeur''', '''- **Un outil par bloc** : un PDF peut mêler des pages natives et des pages scannées (décision 28). Chaque bloc garde l'outil qui l'a lu ; deux blocs d'une même page peuvent avoir été lus par deux outils.
- **`source_texte` à côté de `type_bloc`** : le type dit ce que le bloc contient (du texte, une image, un tableau), la source dit d'où vient ce texte :

    | Source | Sens |
    |---|---|
    | `natif` | le texte visible du PDF, tel quel |
    | `invisible` | une couche de texte invisible déjà présente dans le PDF : la reconnaissance faite par quelqu'un d'autre |
    | `reconnu` | une reconnaissance de caractères faite par nous, sur l'image de la page |

  Une page scannée et reconnue donne donc des blocs `texte` de source `reconnu`. Seul un texte `natif` est le texte du PDF lui-même ; les deux autres sont ce qu'un outil a cru y lire. La confiance qu'on accorde à une information viendra plus tard de cette source : elle n'est pas stockée.
- **Pas de valeur par défaut** : chaque bloc doit dire qui l'a lu. Un oubli est refusé par la base, au lieu d'être rempli en silence.
- **`CHECK` plutôt qu'un type énuméré** : ajouter une valeur''')

# --- ligne
rep('''| `texte` | `text` | `Sont exclus les dommages résul-` | Le texte brut, exactement tel que lu. |''',
    '''| `texte` | `text` | `Sont exclus les dommages résul-` | Le texte brut, exactement tel que lu ; pour un texte `reconnu`, sans les marques de Markdown. |''')
rep('''| `x0`, `y0` | `double precision` | `56.7`, `118.2` | Coin haut gauche, en points, sur la page affichée. |''',
    '''| `x0`, `y0` | `double precision` | `56.7`, `118.2` | Coin haut gauche, en points, sur la page affichée. Exact pour un texte `natif` (voir plus bas). |''')
rep('''  - seul un bloc de type `texte` contient des lignes.
''', '''  - seul un bloc de type `texte` contient des lignes ;
  - la ligne d'un bloc `reconnu` qu'on n'a pas pu rapprocher d'une ligne de l'outil de position prend le rectangle de son bloc, et elle est signalée.
''')
rep('''- **Coordonnées sur la page, pas dans le bloc** :''', '''- **La position d'une ligne reconnue vient d'un second outil.** L'outil de reconnaissance (Mistral OCR) rend le texte et un rectangle par paragraphe, pas par ligne. Les lignes et leurs positions viennent d'un outil gratuit qui repère les lignes sur l'image (ou de la couche invisible du PDF, quand elle existe) ; le texte de Mistral y est rapproché mot à mot. Cet outil est noté dans `lecture.methode`. Quand le rapprochement échoue, la ligne garde le rectangle de son bloc : elle reste citable, à l'endroit près.
- **Coordonnées sur la page, pas dans le bloc** :''')

# --- segment
rep('''  - une ligne n'a des segments que si sa lecture a `avec_segments` vrai, et dans ce cas chaque ligne en a.''',
    '''  - une ligne n'a des segments que si sa lecture a `avec_segments` vrai et que son bloc est `natif` ; dans ce cas, chaque ligne d'un bloc `natif` en a.''')
rep('''- **Table facultative** : la mise en forme est un indice utile, mais tous les outils ne la donnent pas.''',
    '''- **Seulement pour le texte natif** : la police, la taille et la couleur sont lues dans le PDF. Un texte reconnu sur une image n'en a pas ; un texte invisible a la police d'un logiciel de reconnaissance, qui ne dit rien de la mise en page.
- **Table facultative** : la mise en forme est un indice utile, mais tous les outils ne la donnent pas.''')

# --- document
rep('''- **`producteur` et `createur` aident à vérifier qu'un PDF est natif** (décision 27). Ils disent quel logiciel a fabriqué le fichier : un logiciel de mise en page ou de traitement de texte (InDesign, Word) annonce un PDF natif, un logiciel de numérisation annonce un scan. C'est un indice, affiché dans les messages de refus, jamais une règle : ces champs sont facultatifs et faciles à modifier.''',
    '''- **`producteur` et `createur` disent d'où vient le fichier.** Un logiciel de mise en page ou de traitement de texte (InDesign, Word) annonce un PDF natif, un logiciel de numérisation annonce un scan. Ajoutés pour la décision 27, ils restent un indice, affiché dans les messages, jamais une règle : ces champs sont facultatifs et faciles à modifier, et le PDF C montre qu'un fichier fait avec InDesign peut contenir des pages scannées (décision 28).''')
rep('''ils n'aident pas à savoir si le PDF est natif, et peuvent''',
    '''ils n'aident pas à savoir comment le PDF a été fabriqué, et peuvent''')

# --- migrations
rep('''| `006_document_natif.sql` | `document` : colonnes `producteur`, `createur`, `chiffre` | écrite |
''', '''| `006_document_natif.sql` | `document` : colonnes `producteur`, `createur`, `chiffre` | écrite |
| `007_bloc_source.sql` | `bloc` : colonnes `outil`, `version_outil`, `source_texte` | écrite |
''')

# --- décisions
rep('''si elle est vraie, chaque ligne de la lecture a des segments ;''',
    '''si elle est vraie, chaque ligne d'un bloc `natif` a des segments, et seules celles-là en ont (décision 28) ;''')
rep('''(`nom_fichier`, `outil`, `version_outil`, `methode`,''',
    '''(`nom_fichier`, `outil`, `version_outil` et `methode` de la lecture, `outil` et `version_outil` du bloc,''')
rep('''27. **PDF natifs seulement.** Un PDF scanné est refusé, même s'il a une couche de texte invisible ajoutée par une reconnaissance de caractères : son texte n'est pas celui du contrat, mais ce qu'un logiciel a cru y lire, et une citation « mot pour mot » n'aurait plus de sens. Le contrôle est fait sur la lecture, avant tout enregistrement (une anomalie refuse toute la lecture) :''',
    '''27. ~~**PDF natifs seulement.** Un PDF scanné est refusé, même s'il a une couche de texte invisible ajoutée par une reconnaissance de caractères : son texte n'est pas celui du contrat, mais ce qu'un logiciel a cru y lire, et une citation « mot pour mot » n'aurait plus de sens. Le contrôle est fait sur la lecture, avant tout enregistrement (une anomalie refuse toute la lecture) :~~ **Remplacée par la décision 28.** Seuls le refus du PDF à mot de passe et l'acceptation du PDF protégé contre la copie restent en vigueur. Les règles qui s'appliquaient :''')
ancien = '''    Les règles sont choisies pour ne refuser aucun PDF natif : sur nos quatre conditions générales, toutes natives, « une page sans texte » aurait refusé deux d'entre elles (couverture, pages blanches), et « une image pleine page » une (images de fond sous le texte). Le producteur et le créateur figurent dans les messages comme indice, jamais comme règle. Les cas signalés sont affichés par la commande, pas enregistrés : ils se retrouvent à partir de la base (une page sans ligne ni cellule ; un bloc `image` qui couvre la page), à condition que le lecteur enregistre chaque image comme un bloc `image`.'''
rep(ancien, '    ~~' + ancien.strip() + '''~~
28. **Tous les types de PDF, lus en deux passes, un outil par bloc.** Elle remplace la décision 27.

    **Raison.** Le PDF C, fabriqué avec un logiciel de mise en page, contient 7 pages qui sont des images portant une couche de texte invisible (une reconnaissance de caractères faite avant nous). « Natif » est donc la propriété d'un morceau de page, pas d'un fichier. Refuser ces PDF ferait perdre des pages entières du contrat (conditions d'assurabilité, dispositions en cas de sinistre, résiliation) ; les accepter en bloc mêlerait, sans le dire, le texte du PDF et ce qu'un logiciel a cru y lire.

    **Les deux passes.**
    - **Première passe, gratuite** : chaque page est analysée au niveau des blocs (texte visible, texte invisible, images et leur surface), pour comprendre comment elle est construite et choisir l'outil de chaque bloc. Une page est au moins un bloc, elle-même, même entièrement scannée. L'outil et les règles de cette passe sont ceux de la lecture (`lecture.outil`, `lecture.methode`).
    - **Seconde passe** : chaque bloc est lu par l'outil choisi, et un seul (`bloc.outil`, `bloc.version_outil`). Le bloc dit d'où vient son texte (`bloc.source_texte` : `natif`, `invisible` ou `reconnu`) ; `type_bloc` ne change pas.

    **L'outil payant.** Seules les pages qui ont un bloc à reconnaître sont envoyées à Mistral OCR, en entier (son prix se compte par page) ; on ne garde que les blocs qu'il rend dans les zones à reconnaître, le reste de la page étant lu en natif. Avant tout envoi, une estimation du coût est annoncée et l'accord de Stéphane attendu. Chaque réponse est gardée : on ne paie jamais deux fois la même page.

    **Le texte invisible déjà présent** n'est pas pris comme texte par défaut : celui du PDF C est mauvais (« C o n diti o n s »), et ces pages sont reconnues par Mistral OCR. Il peut servir à placer les lignes reconnues (table `ligne`). La source `invisible` reste prévue pour le jour où l'on saura mesurer la qualité d'une couche invisible.

    **Ce qui reste.** Un PDF qui exige un mot de passe pour s'ouvrir est refusé : on ne peut rien en lire. Un PDF protégé contre la copie est accepté, avec `chiffre = true`. Une citation tirée d'un bloc qui n'est pas `natif` n'est pas le texte du PDF mais ce qu'un outil y a lu : sa source le dit, et la couche métier en tiendra compte.''')
p.write_text(t, encoding="utf-8", newline="\r\n")
