from pathlib import Path

p = Path("bdd/SCHEMA.md")
t = p.read_text(encoding="utf-8")


def rep(old, new):
    global t
    assert t.count(old) == 1, old
    t = t.replace(old, new)


# --- 4 : état de la couche 1
rep("| créée (migrations 000 à 005) |", "| créée (migrations 000 à 005) ; 006 et 007 écrites, pas encore appliquées |")

# --- 5 : exemples de version
rep("| `version_outil` | `text` | `0.11.4` | Sa version exacte. |", "| `version_outil` | `text` | `2.2` | Sa version exacte. |")
rep("| `version_outil` | `text` | `1.26.5` | Sa version exacte. |", "| `version_outil` | `text` | `2.2` | Sa version exacte. |")

# --- diagramme
rep('''    page ||--o{ bloc : "contient"
''', '''    page ||--o{ bloc : "contient"
    page ||--o{ reponse_outil : "est reconnue par"
''')
rep('''    ligne {
        bigint id PK''', '''    reponse_outil {
        bigint id PK
        bigint page_id FK
        text outil
        text version_outil
        jsonb reglages
        text contenu "réponse exacte"
        text markdown "facultatif"
        integer duree_ms
        numeric prix "dollars US"
        char64 empreinte "SHA-256 du contenu"
        timestamptz recue_le
    }
    ligne {
        bigint id PK''')

# --- table reponse_outil (avant ligne)
rep('''### Table `ligne`
''', '''### Table `reponse_outil`

**Rôle.** La réponse d'un outil de reconnaissance (PaddleOCR-VL, Mistral OCR) pour une page, gardée **telle que reçue**, à part des lignes qu'on en tire. Chaque outil essayé par la cascade (décision 28) y laisse sa réponse, qu'elle ait été retenue ou non. PyMuPDF n'y figure pas : sa source est le PDF lui-même, qu'on peut toujours relire.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `page_id` | `bigint` | `12` | La page reconnue. |
| `outil` | `text` | `paddleocr-vl` | L'outil qui a répondu. |
| `version_outil` | `text` | `3.7.0` | Sa version exacte (pour Mistral OCR, le nom exact du modèle, par exemple `mistral-ocr-4-1`). |
| `reglages` | `jsonb` | `{"dpi": 200, "lang": "fr"}` | Les réglages de l'appel : résolution de l'image, langue, options. Vide (`{}`) si l'outil a tourné sans réglage. |
| `contenu` | `text` | `{"pages": […]}` | La réponse exacte de l'outil, sans rien changer : blocs, rectangles, scores, Markdown. |
| `markdown` | `text` | `## Article 4…` | Le Markdown de la page, tel que l'outil le rend ; vide si l'outil n'en rend pas. |
| `duree_ms` | `integer` | `48200` | Le temps de l'appel, en millisecondes. |
| `prix` | `numeric` | `0.004` | Le prix de l'appel, en dollars US (la monnaie de facturation de Mistral) ; `0` pour un outil local. |
| `empreinte` | `char(64)` | `9f2c…` | SHA-256 de `contenu`, en hexadécimal minuscule. |
| `recue_le` | `timestamptz` | `2026-12-02 14:06:12+01` | Date de la réponse. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `page_id` : obligatoire, clé étrangère vers `page(id)`, `ON DELETE CASCADE`.
- `outil`, `version_outil` : obligatoires, avec au moins un caractère visible.
- `reglages` : obligatoire, `'{}'` par défaut.
- `contenu` : obligatoire, avec au moins un caractère visible.
- `markdown` : facultatif.
- `duree_ms` : obligatoire, positif ou nul.
- `prix` : obligatoire, positif ou nul et fini (`CHECK (prix >= 0 AND prix < 'Infinity')`).
- `empreinte` : obligatoire, `CHECK (empreinte ~ '^[0-9a-f]{64}$')`.
- `recue_le` : obligatoire, vaut par défaut l'heure d'insertion.
- **Unique : (`page_id`, `outil`, `version_outil`)**. Une page n'est reconnue qu'une fois par un même outil, dans une lecture.
- **Contrôlé par le code d'insertion** : `empreinte` est le SHA-256 de `contenu` ; `markdown` est recopié de la réponse tel quel, sans retouche.

**Raison des choix.**

- **La réponse exacte, à part** : les lignes, leurs positions et leur texte sont tirés de cette réponse par des règles du projet (notées dans `lecture.methode`). Si une règle change, on refait les lignes à partir de la réponse gardée, sans relancer l'outil, et sans repayer Mistral. C'est aussi la preuve de ce que l'outil a lu.
- **`contenu` en `text`, pas en `jsonb`** : `jsonb` réordonne les clés et retire les espaces. `text` garde la réponse octet pour octet, et l'empreinte reste vérifiable.
- **`markdown` à part, même quand il est aussi dans `contenu`** : PaddleOCR-VL rend son Markdown à côté de son JSON, Mistral OCR dedans. La colonne donne le Markdown au même endroit pour tous les outils. Ses titres, son gras et ses listes sont une information de lecture, qu'on garde telle que lue.
- **`reglages` en `jsonb`** : les réglages diffèrent d'un outil à l'autre ; ce sont nos propres valeurs, qu'on lit par clé, pas une réponse à garder octet pour octet. Deux réglages différents peuvent donner deux textes différents : sans eux, on ne pourrait pas expliquer l'écart.
- **`duree_ms` et `prix`** : la cascade passe du plus simple au plus lourd ; le temps et le prix réels de chaque outil disent ce que coûte une lecture, et vérifient les estimations annoncées avant un envoi à Mistral.
- **`numeric` pour le prix** : un prix ne doit pas subir les arrondis d'un nombre à virgule flottante.
- **Rattachée à la page d'une lecture** : la réponse fait partie de la lecture, et part avec elle (`CASCADE`). Le cache qui évite de payer deux fois est en dehors de la base, et retrouve une réponse par l'empreinte du document, le numéro de page, l'outil, sa version et ses réglages.

### Table `ligne`
''')

# --- migrations prévues
rep('''| `007_bloc_source.sql` | `bloc` : colonnes `outil`, `version_outil`, `source_texte` | écrite |
''', '''| `007_bloc_source.sql` | `bloc` : colonnes `outil`, `version_outil`, `source_texte` | écrite |
| `008_reponse_outil.sql` | `reponse_outil` | prévue |
''')

# --- décision 28
rep('''    - **Seconde passe** : chaque bloc est lu par l'outil choisi, et un seul (`bloc.outil`, `bloc.version_outil`).''',
    '''    - **Seconde passe** : chaque bloc est lu par l'outil choisi, puis, si les contrôles le jugent mauvais, par l'outil suivant de la cascade. Le bloc garde l'outil retenu, et un seul (`bloc.outil`, `bloc.version_outil`).''')
rep('''    **Les outils de reconnaissance, en cascade.** Le texte visible est lu par PyMuPDF. Un bloc à reconnaître est lu, en local, par PaddleOCR-VL (gratuit). Une fois le site déployé, s'il faut lire tout de suite un PDF déposé, il est lu par Mistral OCR, payé à la page : pour un faible volume, c'est moins cher que de louer une carte graphique en permanence. Avant tout envoi à Mistral, on annonce une estimation du coût et on attend l'accord de Stéphane ; chaque réponse est gardée, pour ne jamais payer deux fois la même page.

    Une page qui a un bloc à reconnaître est donnée en entier à l'outil de reconnaissance (Mistral OCR compte son prix par page) ; on ne garde que les blocs qu'il rend dans les zones à reconnaître, le reste de la page étant lu en natif.''',
    '''    **Tout est lu à l'ingestion.** Les conditions générales sont des documents connus, mis à jour en général une fois par an : chaque document est lu en entier quand on l'ajoute à la base, avec tous les outils dont il a besoin. Rien n'est lu au moment d'une question.

    **Les outils de lecture, en cascade.** Chaque bloc est d'abord lu par l'outil le plus simple. On passe à l'outil suivant seulement quand des contrôles automatiques montrent que le résultat est mauvais : PyMuPDF (le texte du PDF), puis PaddleOCR-VL (reconnaissance en local, gratuite), puis Mistral OCR (payant). Avant tout envoi à Mistral, une estimation du coût est annoncée et l'accord de Stéphane attendu. Un bloc encore mauvais après Mistral OCR est enregistré avec le meilleur résultat obtenu, et signalé pour être relu. `bloc.outil` est l'outil retenu. La réponse de chaque outil de reconnaissance essayé est gardée (table `reponse_outil`) : on voit pourquoi on est passé au suivant, et on ne paie jamais deux fois.

    Une page qui a un bloc à reconnaître est donnée en entier à l'outil de reconnaissance (Mistral OCR compte son prix par page) : une page n'est reconnue qu'une fois par outil. Le contrôle, lui, se fait bloc par bloc ; on ne garde que les blocs rendus dans les zones à reconnaître, le reste de la page étant lu en natif.

    **Les contrôles qui font passer à l'outil suivant** (seuils provisoires : ils sont vérifiés sur nos quatre conditions générales avant d'entrer dans le code, avec pour critères qu'aucun bloc natif des PDF A, B et D ne passe à PaddleOCR-VL, et que les 7 pages scannées du PDF C y passent) :

    | N° | Contrôle | Passe à l'outil suivant si |
    |---|---|---|
    | | **De PyMuPDF à PaddleOCR-VL** | |
    | P1 | Texte visible dans une zone couverte par une image | aucun : rien à lire en natif |
    | P2 | Texte invisible sur la page | il y en a : c'est un scan, et la couche invisible n'est pas fiable |
    | P3 | Caractères illisibles : caractère de remplacement (U+FFFD), zone privée d'Unicode, caractères de contrôle | plus de 1 % des caractères (une police sans table de correspondance) |
    | P4 | Lettres isolées (« C o n diti o n s ») | plus de 5 % des mots |
    | | **De PaddleOCR-VL à Mistral OCR** | |
    | V1 | Confiance de PP-OCR sur les lignes du bloc | moyenne sous 0,90, ou une ligne sous 0,60 |
    | V2 | Lettres isolées | plus de 5 % des mots |
    | V3 | Accord entre PaddleOCR-VL et PP-OCR : part des mots retrouvés, dans l'ordre | moins de 95 % |
    | V4 | Boucle : la même suite de 5 mots répétée au moins 3 fois | une seule suffit (les modèles de vision se mettent parfois à répéter) |
    | V5 | Nombre de mots de PaddleOCR-VL comparé à PP-OCR | écart de plus de 10 % (du texte oublié ou inventé) |
    | V6 | Lignes de PP-OCR qu'aucun bloc de PaddleOCR-VL ne couvre | plus de 5 % des lignes de la page |
    | | **Après Mistral OCR** | |
    | M1 | V2, V4 et V5, et la confiance que rend Mistral | sous les seuils : le bloc est signalé, sans autre outil |''')

# --- questions ouvertes
rep('''- **Les renvois vers un tableau ou une page**''', '''- **Les PDF inconnus déposés par un utilisateur** (par exemple ses conditions particulières) : quand et comment les lire, sachant qu'ils ne sont pas connus à l'avance et qu'un utilisateur attend la réponse. Tout est lu à l'ingestion pour les conditions générales (décision 28) ; ce cas-là reste à décider.
- **Les renvois vers un tableau ou une page**''')

p.write_text(t, encoding="utf-8", newline="\n")
