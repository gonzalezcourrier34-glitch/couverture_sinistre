from pathlib import Path

p = Path("bdd/SCHEMA.md")
t = p.read_text(encoding="utf-8")


def rep(old, new):
    global t
    assert t.count(old) == 1, old
    t = t.replace(old, new)


# ------------------------------------------------------------------ diagramme
rep('''    ligne ||--o{ segment : "se découpe en"
''', '''    ligne ||--o{ segment : "se découpe en"
    ligne ||--o{ marque : "porte"
    reponse_outil |o--o{ bloc : "a donné"
''')
rep('''        text source_texte "natif, invisible, reconnu"
        double x0''', '''        text source_texte "natif, invisible, reconnu"
        bigint reponse_outil_id FK "bloc reconnu seulement"
        double x0''')
rep('''        jsonb reglages
        text contenu "réponse exacte"
        text markdown "facultatif"
        integer duree_ms
        numeric prix "dollars US"
        char64 empreinte "SHA-256 du contenu"
        timestamptz recue_le
    }''', '''        jsonb reglages
        text materiel "cpu, gpu, api"
        char64 empreinte_image "SHA-256 de l'image envoyée"
        text contenu "réponse exacte, vide si erreur"
        text markdown "facultatif"
        text erreur "vide si réponse"
        integer duree_ms
        numeric prix "dollars US"
        integer pages_facturees "facultatif"
        char64 empreinte "SHA-256 du contenu"
        timestamptz recue_le
    }''')
rep('''        char7 couleur "#RRGGBB, facultative"
    }''', '''        char7 couleur "#RRGGBB, facultative"
    }
    marque {
        bigint id PK
        bigint ligne_id FK
        integer debut "en caractères, à partir de 0"
        integer fin "non comprise"
        text nature "titre, gras, italique, liste"
        integer niveau "titre seulement"
    }''')

# ------------------------------------------------------------------ bloc : reponse_outil_id
rep('''| `source_texte` | `text` | `natif` | D'où vient le texte du bloc : `natif`, `invisible` ou `reconnu` ; vide pour un bloc `image`. |
''', '''| `source_texte` | `text` | `natif` | D'où vient le texte du bloc : `natif`, `invisible` ou `reconnu` ; vide pour un bloc `image`. |
| `reponse_outil_id` | `bigint` | `4` | La réponse de l'outil de reconnaissance dont le bloc est tiré ; vide si le bloc n'est pas `reconnu`. |
''')
rep('''- **Ajoutées par la migration 007** : `outil`, `version_outil` et `source_texte`.''',
    '''- `reponse_outil_id` : facultatif, clé étrangère vers `reponse_outil(id)`.
- **Un bloc reconnu dit de quelle réponse il vient, et lui seul** : `CHECK ((source_texte IS NOT DISTINCT FROM 'reconnu') = (reponse_outil_id IS NOT NULL))`.
- **Index sur `reponse_outil_id`** (`CREATE INDEX bloc_reponse_outil_id ON bloc (reponse_outil_id);`), selon la règle générale des clés étrangères.
- **Ajoutée par la migration 008** : `reponse_outil_id`.
- **Ajoutées par la migration 007** : `outil`, `version_outil` et `source_texte`.''')
rep('''- **Contrôlé par le code d'insertion** : le rectangle tient dans la page (`x1 <= largeur`, `y1 <= hauteur`).
''', '''- **Contrôlé par le code d'insertion** :
  - le rectangle tient dans la page (`x1 <= largeur`, `y1 <= hauteur`) ;
  - la réponse d'un bloc reconnu est une réponse réussie (sans `erreur`), de la même page, et de l'outil du bloc (même `outil`, même `version_outil`).
''')
rep('''- **Pas de valeur par défaut** : chaque bloc doit dire qui l'a lu.''',
    '''- **`reponse_outil_id`** : d'un bloc reconnu, on remonte directement à la réponse exacte de l'outil, donc à son Markdown, à ses scores et à ses réglages. Pas de `ON DELETE` : la réponse et le bloc partent ensemble avec leur page, mais on ne peut pas supprimer seule une réponse dont un bloc est tiré.
- **Pas de valeur par défaut** : chaque bloc doit dire qui l'a lu.''')

# ------------------------------------------------------------------ reponse_outil : quatre colonnes de plus
rep('''| `reglages` | `jsonb` | `{"dpi": 200, "lang": "fr"}` | Les réglages de l'appel : résolution de l'image, langue, options. Vide (`{}`) si l'outil a tourné sans réglage. |
| `contenu` | `text` | `{"pages": […]}` | La réponse exacte de l'outil, sans rien changer : blocs, rectangles, scores, Markdown. |
| `markdown` | `text` | `## Article 4…` | Le Markdown de la page, tel que l'outil le rend ; vide si l'outil n'en rend pas. |
| `duree_ms` | `integer` | `48200` | Le temps de l'appel, en millisecondes. |
| `prix` | `numeric` | `0.004` | Le prix de l'appel, en dollars US (la monnaie de facturation de Mistral) ; `0` pour un outil local. |
| `empreinte` | `char(64)` | `9f2c…` | SHA-256 de `contenu`, en hexadécimal minuscule. |''',
    '''| `reglages` | `jsonb` | `{"dpi": 200, "lang": "fr"}` | Les réglages de l'appel : résolution de l'image, langue, options. Vide (`{}`) si l'outil a tourné sans réglage. |
| `materiel` | `text` | `gpu` | Où l'outil a tourné : `cpu`, `gpu` (sur la machine d'ingestion) ou `api` (service distant). |
| `empreinte_image` | `char(64)` | `5b1e…` | SHA-256 de l'image de la page donnée à l'outil. |
| `contenu` | `text` | `{"pages": […]}` | La réponse exacte de l'outil, sans rien changer : blocs, rectangles, scores, Markdown ; vide si l'appel a échoué. |
| `markdown` | `text` | `## Article 4…` | Le Markdown de la page, tel que l'outil le rend ; vide si l'outil n'en rend pas. |
| `erreur` | `text` | `délai dépassé (120 s)` | Le message d'un appel qui a échoué ; vide si l'outil a répondu. |
| `duree_ms` | `integer` | `48200` | Le temps de l'appel, en millisecondes. |
| `prix` | `numeric` | `0.004` | Le prix de l'appel, en dollars US (la monnaie de facturation de Mistral) ; `0` pour un outil local. |
| `pages_facturees` | `integer` | `1` | Le nombre de pages que le service déclare avoir facturées ; vide pour un outil local. |
| `empreinte` | `char(64)` | `9f2c…` | SHA-256 de `contenu`, en hexadécimal minuscule ; vide si l'appel a échoué. |''')
rep('''- `reglages` : obligatoire, `'{}'` par défaut.
- `contenu` : obligatoire, avec au moins un caractère visible.
- `markdown` : facultatif.
- `duree_ms` : obligatoire, positif ou nul.
- `prix` : obligatoire, positif ou nul et fini (`CHECK (prix >= 0 AND prix < 'Infinity')`).
- `empreinte` : obligatoire, `CHECK (empreinte ~ '^[0-9a-f]{64}$')`.''',
    '''- `reglages` : obligatoire, `'{}'` par défaut.
- `materiel` : obligatoire, `CHECK (materiel IN ('cpu', 'gpu', 'api'))`.
- `empreinte_image` : obligatoire, `CHECK (empreinte_image ~ '^[0-9a-f]{64}$')`.
- `contenu` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `markdown` : facultatif.
- `erreur` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- **Une réponse ou une erreur, jamais les deux** : `CHECK ((contenu IS NULL) <> (erreur IS NULL))`.
- **Un Markdown seulement avec une réponse** : `CHECK (markdown IS NULL OR contenu IS NOT NULL)`.
- `duree_ms` : obligatoire, positif ou nul.
- `prix` : obligatoire, positif ou nul et fini (`CHECK (prix >= 0 AND prix < 'Infinity')`).
- `pages_facturees` : facultatif ; s'il est rempli, positif ou nul.
- `empreinte` : facultatif ; s'il est rempli, `CHECK (empreinte ~ '^[0-9a-f]{64}$')`.
- **L'empreinte va avec le contenu** : `CHECK ((empreinte IS NULL) = (contenu IS NULL))`.''')
rep('''- **Unique : (`page_id`, `outil`, `version_outil`)**. Une page n'est reconnue qu'une fois par un même outil, dans une lecture.
- **Contrôlé par le code d'insertion** : `empreinte` est le SHA-256 de `contenu` ; `markdown` est recopié de la réponse tel quel, sans retouche.''',
    '''- **Unique : (`page_id`, `outil`, `version_outil`)**. Une page n'est reconnue qu'une fois par un même outil, dans une lecture.
- **Contrôlé par le code d'insertion** :
  - `empreinte` est le SHA-256 de `contenu`, et `empreinte_image` celui de l'image donnée à l'outil ;
  - `markdown` est recopié de la réponse tel quel, sans retouche ;
  - un nouvel essai après une erreur remplace la ligne en erreur : on garde le dernier essai de chaque outil.''')
rep('''- **`numeric` pour le prix** : un prix ne doit pas subir les arrondis d'un nombre à virgule flottante.''',
    '''- **`numeric` pour le prix** : un prix ne doit pas subir les arrondis d'un nombre à virgule flottante.
- **`materiel`** : une même page prend environ une minute pour PP-OCR sur le processeur de la machine d'ingestion, et bien moins sur sa carte graphique. Sans le matériel, deux durées ne se comparent pas.
- **`empreinte_image`** : elle prouve que deux outils ont lu la même image (même page, même résolution), et sert de clé au cache.
- **`pages_facturees`** : ce que le service dit avoir facturé (pour Mistral, `usage_info`) ; il vérifie `prix`, calculé par nous.
- **`erreur`** : un appel qui échoue (délai dépassé, refus du service) fait aussi passer à l'outil suivant de la cascade ; il doit laisser une trace, avec sa durée et son prix éventuel.''')

# ------------------------------------------------------------------ segment : règle symétrique
rep('''  - une ligne n'a des segments que si sa lecture a `avec_segments` vrai et que son bloc est `natif` ; dans ce cas, chaque ligne d'un bloc `natif` en a.''',
    '''  - une ligne n'a des segments que si sa lecture a `avec_segments` vrai et que son bloc est `natif` ; dans ce cas, chaque ligne d'un bloc `natif` en a. Symétrique : seules les lignes d'un bloc `reconnu` ont des marques (table `marque`) ; une ligne d'un bloc `invisible` n'a ni segment ni marque.''')

# ------------------------------------------------------------------ table marque et vue mise_en_forme (avant cellule)
rep('''### Table `cellule`
''', '''### Table `marque`

**Rôle.** Un morceau d'une ligne **reconnue** que l'outil de reconnaissance a marqué dans son Markdown : titre (`#`, `##`…), gras (`**…**`), italique (`*…*`) ou élément de liste (`- `). C'est l'équivalent, pour le texte reconnu, de ce que `segment` est pour le texte natif : un indice de mise en forme, jamais une preuve. Le Markdown lui-même reste tel que reçu dans `reponse_outil.markdown` ; `ligne.texte` garde le texte sans les signes, tel qu'il est imprimé.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `ligne_id` | `bigint` | `1` | La ligne marquée. |
| `debut` | `integer` | `0` | Position du premier caractère marqué dans `ligne.texte`, à partir de 0. |
| `fin` | `integer` | `11` | Position juste après le dernier caractère marqué (non comprise). |
| `nature` | `text` | `gras` | `titre`, `gras`, `italique` ou `liste`. |
| `niveau` | `integer` | `2` | Le niveau d'un titre (`#` = 1, `##` = 2…) ; vide pour les autres natures. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `ligne_id` : obligatoire, clé étrangère vers `ligne(id)`, `ON DELETE CASCADE`.
- `debut` : obligatoire, positif ou nul ; `fin` : obligatoire, `fin > debut`.
- `nature` : obligatoire, `CHECK (nature IN ('titre', 'gras', 'italique', 'liste'))`.
- `niveau` : facultatif ; s'il est rempli, `CHECK (niveau BETWEEN 1 AND 6)`.
- **Un niveau pour un titre, et seulement pour lui** : `CHECK ((nature = 'titre') = (niveau IS NOT NULL))`.
- **Unique : (`ligne_id`, `nature`, `debut`)**.
- **Contrôlé par le code d'insertion** :
  - `fin` ne dépasse pas la longueur de `ligne.texte` ;
  - deux marques de même nature sur une ligne ne se chevauchent pas ; deux natures différentes le peuvent (un titre en gras) ;
  - seules les lignes d'un bloc `reconnu` ont des marques (règle symétrique de celle des segments) ;
  - la règle qui retire les signes de Markdown du texte et en tire les marques est notée dans `lecture.methode`.

**Raison des choix.**

- **Le Markdown est une information de lecture** : un titre ou un gras rendu par l'outil aide la couche métier à retrouver le plan. On le garde deux fois, sous deux formes, sans casser aucune règle : tel que reçu dans `reponse_outil.markdown` (la preuve), et repéré sur les lignes dans `marque` (l'indice, prêt à servir).
- **Le texte de la ligne reste celui imprimé** : le PDF n'imprime pas `**`. Garder les signes dans `ligne.texte` casserait la citation mot pour mot ; les marques disent où ils étaient.
- **Ce n'est pas un calcul qu'on pourrait faire en SQL** : retrouver les marques demande de lire le Markdown et de le rapprocher des lignes. Comme les lignes elles-mêmes, ce sont des résultats de lecture ; si la règle change, on les refait à partir de la réponse gardée, sans relancer l'outil (décision 9 : on ne stocke pas ce qu'une requête peut calculer).
- **Une table à part de `segment`** : leurs règles s'opposent. Un segment couvre toute la ligne, sans chevauchement, avec une police et une taille obligatoires ; une marque ne couvre que le morceau marqué, peut en chevaucher une autre, et n'a ni police ni taille. Une seule table rendrait ces colonnes facultatives, et ses règles dépendraient de la source : la base ne pourrait plus les vérifier. La vue `mise_en_forme` les réunit pour la lecture.
- **Positions en caractères, début compris, fin non comprise**, comme `segment`.

### Vue `mise_en_forme`

**Rôle.** Réunir, pour la lecture, la mise en forme du texte natif (`segment`) et celle du texte reconnu (`marque`) : la couche métier ne lit qu'un seul endroit, et sait d'où vient chaque indice.

```sql
CREATE VIEW mise_en_forme AS
SELECT s.ligne_id, s.debut, s.fin, 'natif' AS source_texte,
       s.gras, s.italique, NULL::integer AS titre_niveau, NULL::boolean AS liste
FROM segment s
UNION ALL
SELECT m.ligne_id, m.debut, m.fin, 'reconnu' AS source_texte,
       CASE WHEN m.nature = 'gras' THEN true END,
       CASE WHEN m.nature = 'italique' THEN true END,
       m.niveau,
       CASE WHEN m.nature = 'liste' THEN true END
FROM marque m;
```

**À savoir.**

- **`NULL` veut dire « pas d'indication »**, `false` veut dire « non ». Un segment dit toujours si le morceau est en gras ou non (`true` ou `false`) ; une marque ne dit que ce qu'elle marque (une marque `gras` ne dit rien de l'italique).
- Un segment ne connaît ni titre ni liste : ces colonnes y sont vides. Pour le texte natif, le titre se déduit plus tard de la taille et de la graisse, dans la couche métier.
- Une ligne peut apparaître plusieurs fois : une fois par segment ou par marque.

### Table `cellule`
''')

# ------------------------------------------------------------------ migrations prévues
rep('''| `008_reponse_outil.sql` | `reponse_outil` | prévue |''',
    '''| `008_reponse_marque.sql` | `reponse_outil`, `marque`, vue `mise_en_forme` ; `bloc` : colonne `reponse_outil_id` | prévue |''')

# ------------------------------------------------------------------ décisions
rep('''## Questions ouvertes''', '''29. **La réponse de chaque outil de reconnaissance est gardée telle que reçue** (table `reponse_outil`), avec ses réglages, son matériel, sa durée, son prix et son éventuelle erreur. Chaque bloc reconnu dit de quelle réponse il vient (`bloc.reponse_outil_id`). Les lignes et les marques en sont tirées par des règles notées dans `lecture.methode`, et peuvent être refaites sans relancer l'outil.
30. **Le Markdown est gardé tel que lu, et repris comme indice.** Il est gardé tel que reçu dans `reponse_outil.markdown` ; ses titres, son gras, son italique et ses listes sont repérés sur les lignes dans la table `marque`. `ligne.texte` garde le texte imprimé, sans les signes. Règle symétrique de celle des segments : seules les lignes d'un bloc `natif` ont des segments, seules celles d'un bloc `reconnu` ont des marques, une ligne d'un bloc `invisible` n'a ni l'un ni l'autre. La vue `mise_en_forme` réunit segments et marques pour la lecture.

## Questions ouvertes''')

p.write_text(t, encoding="utf-8", newline="\n")
