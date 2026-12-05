from pathlib import Path

p = Path("bdd/SCHEMA.md")
t = p.read_text(encoding="utf-8")


def rep(old, new):
    global t
    assert t.count(old) == 1, old
    t = t.replace(old, new)


# --- diagramme
rep('''    page ||--o{ reponse_outil : "est reconnue par"
''', '''    document ||--o{ reponse_outil : "a ses pages reconnues par"
''')
rep('''    reponse_outil {
        bigint id PK
        bigint page_id FK''', '''    reponse_outil {
        bigint id PK
        bigint document_id FK
        integer numero_page "page du fichier"''')

# --- bloc
rep('''  - la réponse d'un bloc reconnu est une réponse réussie (sans `erreur`), de la même page, et de l'outil du bloc (même `outil`, même `version_outil`).''',
    '''  - la réponse d'un bloc reconnu est une réponse réussie (sans `erreur`), du même document et du même numéro de page que le bloc, et de l'outil du bloc (même `outil`, même `version_outil`).''')
rep('''Pas de `ON DELETE` : la réponse et le bloc partent ensemble avec leur page, mais on ne peut pas supprimer seule une réponse dont un bloc est tiré.''',
    '''Pas de `ON DELETE` : supprimer une lecture efface ses blocs, mais laisse les réponses, rattachées au document ; on ne peut pas supprimer une réponse dont un bloc est encore tiré.''')

# --- reponse_outil
rep('''**Rôle.** La réponse d'un outil de reconnaissance (PaddleOCR-VL, Mistral OCR) pour une page, gardée **telle que reçue**, à part des lignes qu'on en tire. Chaque outil essayé par la cascade (décision 28) y laisse sa réponse, qu'elle ait été retenue ou non. PyMuPDF n'y figure pas : sa source est le PDF lui-même, qu'on peut toujours relire.''',
    '''**Rôle.** Un appel à un outil de reconnaissance (PaddleOCR-VL, Mistral OCR) pour une page d'un document, avec sa réponse gardée **telle que reçue**, à part des lignes qu'on en tire. **Chaque tentative est une ligne**, réussie ou non, et rien n'est jamais remplacé : chaque outil essayé par la cascade (décision 28) y laisse sa trace. La table est aussi le cache qui évite de payer deux fois : une lecture réutilise la réponse réussie d'un appel identique, au lieu de relancer l'outil. PyMuPDF n'y figure pas : sa source est le PDF lui-même, qu'on peut toujours relire.''')
rep('''| `page_id` | `bigint` | `12` | La page reconnue. |''',
    '''| `document_id` | `bigint` | `1` | Le document dont une page a été reconnue. |
| `numero_page` | `integer` | `4` | Le numéro de cette page dans le fichier, à partir de 1 (comme `page.numero`). |''')
rep('''- `page_id` : obligatoire, clé étrangère vers `page(id)`, `ON DELETE CASCADE`.
- `outil`, `version_outil` : obligatoires, avec au moins un caractère visible.
- `reglages`''',
    '''- `document_id` : obligatoire, clé étrangère vers `document(id)`, `ON DELETE RESTRICT`.
- `numero_page` : obligatoire, au moins 1.
- `outil`, `version_outil` : obligatoires, avec au moins un caractère visible.
- `reglages`''')
rep('''- **Unique : (`page_id`, `outil`, `version_outil`)**. Une page n'est reconnue qu'une fois par un même outil, dans une lecture.
- **Contrôlé par le code d'insertion** :
  - `empreinte` est le SHA-256 de `contenu`, et `empreinte_image` celui de l'image donnée à l'outil ;
  - `markdown` est recopié de la réponse tel quel, sans retouche ;
  - un nouvel essai après une erreur remplace la ligne en erreur : on garde le dernier essai de chaque outil.''',
    '''- **Une seule réponse réussie pour un même appel** (le verrou « ne jamais payer deux fois ») : index unique partiel `CREATE UNIQUE INDEX reponse_outil_une_reussie ON reponse_outil (document_id, numero_page, empreinte_image, outil, version_outil, reglages) WHERE erreur IS NULL;`. Les échecs n'y sont pas soumis : on peut réessayer après une erreur, jamais après un succès.
- **Index sur `document_id`** (`CREATE INDEX reponse_outil_document_id ON reponse_outil (document_id);`), selon la règle générale des clés étrangères : l'index partiel ci-dessus ne compte pas.
- **Contrôlé par le code d'insertion** :
  - `numero_page` ne dépasse pas `document.nb_pages` ;
  - `empreinte` est le SHA-256 de `contenu`, et `empreinte_image` celui de l'image donnée à l'outil ;
  - `markdown` est recopié de la réponse tel quel, sans retouche ;
  - avant tout appel, le code cherche une réponse réussie pour le même appel, et la réutilise : l'index refuserait d'en enregistrer une seconde.''')
rep('''- **`empreinte_image`** : elle prouve que deux outils ont lu la même image (même page, même résolution), et sert de clé au cache.''',
    '''- **`empreinte_image`** : elle prouve que deux outils ont lu la même image (même page, même résolution). Elle est dans la clé du verrou : si le rendu de la page change (une nouvelle version de PyMuPDF dessine autrement), l'image n'est plus la même, et c'est un autre appel, pas une réponse à réutiliser par erreur.''')
rep('''- **`erreur`** : un appel qui échoue (délai dépassé, refus du service) fait aussi passer à l'outil suivant de la cascade ; il doit laisser une trace, avec sa durée et son prix éventuel.
- **Rattachée à la page d'une lecture** : la réponse fait partie de la lecture, et part avec elle (`CASCADE`). Le cache qui évite de payer deux fois est en dehors de la base, et retrouve une réponse par l'empreinte du document, le numéro de page, l'outil, sa version et ses réglages.''',
    '''- **`erreur`** : un appel qui échoue (délai dépassé, refus du service) fait aussi passer à l'outil suivant de la cascade ; il doit laisser une trace, avec sa durée et son prix éventuel.
- **Toutes les tentatives gardées, sans rien remplacer** : un appel payant qui échoue peut être facturé quand même, et une page qui fait toujours échouer un outil se voit en comptant ses lignes en erreur. Le `prix` des échecs compte dans ce qu'une lecture a coûté.
- **Le verrou est dans la base, pas dans le code** : l'index unique partiel garantit qu'on ne garde qu'une réponse réussie pour un même appel. Deux appels avec des réglages différents ne sont pas le même appel : `reglages` est dans la clé, et `jsonb` rend égaux deux réglages écrits dans un autre ordre.
- **Rattachée au document, pas à la page d'une lecture** : une réponse payée survit à la suppression d'une lecture, et chaque nouvelle lecture du document la réutilise. La base est le cache ; il n'y en a pas d'autre. `ON DELETE RESTRICT`, comme `lecture` : on ne supprime pas sans le vouloir ce qu'on a payé.
- **Le verrou par page de document, pas par image seule** : une page identique dans deux documents (une couverture commune à deux éditions) serait payée deux fois, quelques dixièmes de centime ; en échange, chaque réponse et chaque échec appartiennent à une page précise d'un document précis. Si des éditions partagent un jour beaucoup de pages, on élargira le verrou par une nouvelle migration.''')

# --- décisions
rep('''La réponse de chaque outil de reconnaissance essayé est gardée (table `reponse_outil`) : on voit pourquoi on est passé au suivant, et on ne paie jamais deux fois.''',
    '''Chaque appel à un outil de reconnaissance est gardé, réussi ou non (table `reponse_outil`) : on voit pourquoi on est passé au suivant, et un index unique de la base interdit de garder deux réponses réussies pour un même appel ; on ne paie jamais deux fois.''')
rep('''29. **La réponse de chaque outil de reconnaissance est gardée telle que reçue** (table `reponse_outil`), avec ses réglages, son matériel, sa durée, son prix et son éventuelle erreur. Chaque bloc reconnu dit de quelle réponse il vient (`bloc.reponse_outil_id`).''',
    '''29. **Chaque appel à un outil de reconnaissance est gardé, avec sa réponse telle que reçue** (table `reponse_outil`) : ses réglages, son matériel, sa durée, son prix et son éventuelle erreur. Toutes les tentatives restent, réussies ou non ; rien n'est remplacé. La réponse est rattachée au document et au numéro de page, pas à une lecture : elle survit aux lectures et sert de cache. « Ne jamais payer deux fois » est un verrou de la base : un index unique partiel sur (`document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil`, `reglages`), limité aux réponses réussies. Chaque bloc reconnu dit de quelle réponse il vient (`bloc.reponse_outil_id`).''')

p.write_text(t, encoding="utf-8", newline="\n")
