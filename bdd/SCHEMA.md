# Schéma de la base PostgreSQL

Ce document est la spécification de la base. Chaque table y est décrite avant d'être créée : son rôle, ses colonnes, ses contraintes et la raison des choix. Une table n'est utilisée qu'une fois validée.

## Principe : quatre couches

| Couche | Ce qu'elle décrit | État |
|---|---|---|
| 1. Document | La forme des PDF : fichiers, lectures, pages, blocs, lignes, segments, cellules, plan, sommaire, renvois ; les contrôles de la lecture, le journal des rattachements et celui des activations | créée : migrations 000 à 013 appliquées (006 à 010 le 10 déc. 2026, 011 le 11 déc., 012 et 013 le 16 déc.) |
| 2. Métier | Le catalogue des risques, les clauses, leurs phrases et leurs embeddings, le vocabulaire et ses synonymes, les liens entre clauses et risques | à venir |
| 3. Contrat client (fictif) | L'assuré, son édition des conditions générales, ses conditions particulières et ses avenants | à venir |
| 4. Sinistres | La déclaration, les faits avec leur preuve, la décision | à venir |

Chaque couche s'appuie sur les couches inférieures. La couche document ne sait rien des contrats : elle décrirait de la même façon un PDF qui n'a rien à voir avec l'assurance.

**Au-dessus des couches : la relecture.** Les décisions de l'expert (table `relecture`) ne font partie d'aucune couche : elles visent les contrôles de toutes les couches. Une table peut pointer vers une couche plus basse, jamais vers une couche plus haute ; la relecture, placée au-dessus de toutes, peut donc les viser toutes (décision 35).

## Règles générales

Ces règles valent pour toutes les tables ; les tests de schéma les vérifient sur la base migrée.

- **Chaque clé étrangère est indexée**, directement (un index dont elle est la première colonne) ou par une unicité qui commence par elle (par exemple `UNIQUE (lecture_id, numero)` indexe `page.lecture_id`). Un index partiel (`… WHERE …`) ne compte pas, puisqu'il ne couvre qu'une partie des lignes. Sans index, chaque suppression en cascade et chaque recherche « les pages de cette lecture » parcourrait toute la table.
- **Une coordonnée, une dimension ou une taille est un nombre fini** : ni `NaN` (« pas un nombre »), ni `Infinity`. Cela concerne toutes les colonnes `double precision` : `page.largeur`, `page.hauteur`, les coordonnées de `bloc`, `ligne` et `cellule`, `segment.taille` et `section.y`. Le contrôle s'écrit avec la borne habituelle, par exemple `CHECK (x0 >= 0 AND x0 < 'Infinity')`. La seconde condition est indispensable : pour PostgreSQL, `NaN` est plus grand que tous les nombres, et passerait seul `x0 >= 0` comme `x0 <= x1`.
- **Une suppression ne dépend pas de l'ordre des déclencheurs de clé** (migration 014, erreur n° 53). Chaque clé `ON DELETE CASCADE` vers une table gardée par un déclencheur `<table>_en_cascade` (migration 009) part d'un parent que ce déclencheur accepte : la ligne n'est alors supprimée qu'une fois ce parent parti, par quelque chemin qu'on y arrive. Seule exception : `section_parent_id_meme_lecture` (section → section), dont la cascade ne joue que quand la lecture de la section est déjà supprimée, parent que le déclencheur accepte.
- **Aucune règle de la base ne dépend de la forme rangée d'une valeur** (migration 014, erreur n° 52). Une contrainte, un index, une colonne calculée, une fonction, une vue, un déclencheur ou une politique ne mesure jamais une colonne nue par `pg_column_size`, `pg_column_compression` ou `pg_column_toast_chunk_id` : la valeur arrive compressée ou non selon son chemin (`INSERT … SELECT`, restauration). Une taille se mesure sur une valeur refaite (`colonne::text::jsonb` pour un `jsonb`).
- **Un texte obligatoire a au moins un caractère visible** (`CHECK (colonne ~ '\S')`) quand le document le précise : une valeur faite seulement d'espaces est refusée.
- **Le nom d'un outil s'écrit en deux parties** (`outil` et `version_outil` de `lecture`, `bloc` et `reponse_outil` ; migration 014, décision 43). `outil` est la famille de l'outil ou du modèle ; `version_outil` est ce qui suit, et commence par un chiffre. Le nom exact se reconstitue en « outil-version », et se découpe au premier tiret suivi d'un chiffre : `mistral-ocr` + `2505` donne `mistral-ocr-2505` ; `claude-sonnet` + `5-5` donne `claude-sonnet-5-5` ; `pymupdf` + `1.26.4` donne `pymupdf-1.26.4`. Formes tenues par la base, une contrainte par colonne, nommées `<table>_outil_forme` et `<table>_version_forme` :
  - `outil ~ '^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$' AND length(outil) <= 64` : minuscules, chiffres et tirets ; aucune partie ne commence par un chiffre, sinon un même nom aurait deux découpages (`gpt-4o` + `2024-08-06` ou `gpt` + `4o-2024-08-06`) ;
  - `version_outil ~ '^[0-9][0-9A-Za-z.+-]*$' AND length(version_outil) <= 64`.

  Un alias (`latest`) n'est pas une version : il est refusé. La longueur bornée garde chaque entrée d'index sous la limite de PostgreSQL (2704 octets).

  **Une lecture qui ne vient pas d'un outil suit la même forme** : `outil` dit ce qui l'a produite, `version_outil` la version des règles suivies. Pour une annotation humaine, `outil` vaut `annotation-humaine` et `version_outil` la version du guide d'annotation suivi (`1`, puis `2` quand le guide change) : le nom exact `annotation-humaine-1` se découpe en une seule paire, et deux annotations faites selon des règles différentes ne passent pas pour la même source. **Jamais de nom de personne dans `outil`** : ce n'est pas une famille d'outil, et ce serait une donnée personnelle. La base ne peut pas le refuser (un nom en minuscules a la forme d'un outil) : c'est une règle du code. Savoir qui a annoté demanderait une colonne, à spécifier.

## Diagramme

```mermaid
erDiagram
    document ||--o{ lecture : "est lu par"
    lecture ||--o{ page : "découpe en"
    page ||--o{ bloc : "contient"
    document ||--o{ reponse_outil : "a ses pages reconnues par"
    bloc ||--o{ ligne : "contient"
    ligne ||--o{ segment : "se découpe en"
    ligne ||--o{ marque : "porte"
    reponse_outil |o--o{ bloc : "a donné"
    reponse_outil |o--o{ reponse_outil : "est doublée par"
    lecture ||--o{ section : "a pour plan"
    section |o--o{ section : "contient"
    page ||--o{ section : "situe le titre de"
    ligne |o--o{ section : "porte le titre de"
    lecture ||--o{ entree_sommaire : "a pour sommaire"
    ligne ||--o{ entree_sommaire : "porte"
    section |o--o| entree_sommaire : "est annoncée par"
    bloc ||--o{ cellule : "contient"
    ligne ||--o{ renvoi : "contient"
    section |o--o{ renvoi : "est visée par"
    lecture ||--o{ controle_document : "est contrôlée par"
    page |o--o{ controle_document : "est visée par"
    bloc |o--o{ controle_document : "est visé par"
    ligne |o--o{ controle_document : "est visée par"
    cellule |o--o{ controle_document : "est visée par"
    section |o--o{ controle_document : "est visée par"
    entree_sommaire |o--o{ controle_document : "est visée par"
    renvoi |o--o{ controle_document : "est visé par"
    entree_sommaire |o--o{ rattachement : "est corrigée par"
    renvoi |o--o{ rattachement : "est corrigé par"
    section |o--o{ rattachement : "est retenue par"
    controle_document ||--o{ relecture : "est tranché par"
    document ||--o{ activation : "choisit sa lecture par"
    lecture |o--o{ activation : "est retenue par"
    document {
        bigint id PK
        char64 empreinte UK "SHA-256 du fichier"
        text nom_fichier
        bigint taille_octets
        integer nb_pages
        text producteur "logiciel qui a fabriqué le PDF"
        text createur "logiciel du document d'origine"
        boolean chiffre
        timestamptz ajoute_le
    }
    lecture {
        bigint id PK
        bigint document_id FK
        text outil
        text version_outil
        text methode "découpage, ordre, zones"
        timestamptz lu_le
        integer nb_pages_lues
        boolean avec_segments
    }
    page {
        bigint id PK
        bigint lecture_id FK
        integer numero "à partir de 1"
        double largeur "points PDF"
        double hauteur "points PDF"
        integer rotation "0, 90, 180, 270"
    }
    bloc {
        bigint id PK
        bigint page_id FK
        bigint lecture_id "celle de sa page"
        bigint document_id "celui de sa lecture"
        integer numero_page "celui de sa page"
        integer ordre "ordre de lecture"
        text type_bloc "texte, image, tableau"
        text regle_aiguillage "branche qui a décidé du type"
        text zone "en_tete, corps, pied"
        text outil "qui a lu le bloc"
        text version_outil
        text source_texte "natif, invisible, reconnu"
        bigint reponse_outil_id FK "retenue de sa page et de son outil"
        boolean vise_une_retenue "toujours vrai, calculé"
        double x0
        double y0
        double x1
        double y1
    }
    reponse_outil {
        bigint id PK
        bigint document_id FK
        integer numero_page "page du fichier"
        text outil
        text version_outil
        jsonb reglages
        text materiel "cpu, gpu, api"
        char64 empreinte_image "SHA-256 de l'image envoyée"
        text contenu "réponse exacte, vide si erreur"
        text markdown "facultatif"
        text erreur "vide si réponse"
        bigint doublon_de FK "réussite payée deux fois"
        boolean retenue "calculé : réussite, pas doublon"
        boolean vise_une_retenue "toujours vrai, calculé"
        integer duree_ms
        numeric prix "dollars US"
        integer pages_facturees "facultatif"
        char64 empreinte "SHA-256 du contenu"
        timestamptz recue_le
    }
    ligne {
        bigint id PK
        bigint bloc_id FK
        bigint page_id "celle de son bloc"
        bigint lecture_id "celle de son bloc"
        integer rang "dans le bloc, sans trou"
        text texte "tel que lu"
        double x0
        double y0
        double x1
        double y1
    }
    segment {
        bigint id PK
        bigint ligne_id FK
        integer debut "en caractères, à partir de 0"
        integer fin "non comprise"
        text police
        double taille "points"
        boolean gras
        boolean italique
        char7 couleur "#RRGGBB, facultative"
    }
    marque {
        bigint id PK
        bigint ligne_id FK
        integer debut "en caractères, à partir de 0"
        integer fin "non comprise"
        text nature "titre, gras, italique, liste"
        integer niveau "titre seulement"
    }
    section {
        bigint id PK
        bigint lecture_id FK
        bigint parent_id FK "vide au premier niveau"
        integer rang "parmi les sections de même parent"
        text numero "tel qu'imprimé, facultatif"
        text titre "tel qu'imprimé"
        bigint page_id FK "où la source situe le titre"
        double y "haut du titre, en points"
        bigint ligne_titre_id FK "facultatif"
        text origine "source principale"
    }
    entree_sommaire {
        bigint id PK
        bigint lecture_id FK
        integer rang "ordre dans le sommaire"
        text numero "facultatif"
        text titre "sans points de conduite"
        text page_annoncee "tel qu'imprimé, facultatif"
        bigint ligne_id FK "première ligne"
        bigint section_id FK "facultatif, unique"
    }
    cellule {
        bigint id PK
        bigint bloc_id FK
        bigint lecture_id "celle de son bloc"
        integer rangee "à partir de 1"
        integer colonne "à partir de 1"
        integer fusion_rangees "1 par défaut"
        integer fusion_colonnes "1 par défaut"
        boolean entete
        text texte "brut, vide permis"
        double x0
        double y0
        double x1
        double y1
    }
    renvoi {
        bigint id PK
        bigint ligne_id FK "ligne où il commence"
        bigint lecture_id "celle de sa ligne"
        integer debut "en caractères, à partir de 0"
        integer fin "non comprise"
        text cible_texte "telle qu'écrite"
        text type_cible "section, annexe, tableau, page, externe"
        bigint section_cible_id FK "facultatif"
        text origine "lien_pdf, numerotation, llm, manuel"
    }
    controle_document {
        bigint id PK
        bigint lecture_id FK
        bigint page_id FK "exactement une cible"
        bigint bloc_id FK
        bigint ligne_id FK
        bigint cellule_id FK
        bigint section_id FK
        bigint entree_sommaire_id FK
        bigint renvoi_id FK
        text regle "nom de la règle"
        text version_regle
        text message
        jsonb detail "valeurs, seuils, second choix"
        timestamptz signale_le
    }
    rattachement {
        bigint id PK
        bigint entree_sommaire_id FK "exactement un des deux"
        bigint renvoi_id FK
        bigint section_id FK "vide : rattachement retiré"
        bigint lecture_id "celle de l'élément corrigé"
        text raison
        text decide_par
        timestamptz fait_le
    }
    activation {
        bigint id PK "l'ordre du journal"
        bigint document_id FK
        bigint lecture_id FK "vide : aucune lecture retenue"
        text raison
        text decide_par
        timestamptz fait_le
    }
    relecture {
        bigint id PK
        bigint controle_document_id FK "au-dessus des couches"
        text decision "juste, erreur_corrigee, erreur_ecartee"
        text raison
        text correction "facultatif"
        text relecteur
        timestamptz relu_le
    }
```

## Couche 1 : document

### Table `document`

**Rôle.** Un PDF tel qu'il existe sur le disque. Si le fichier change, même d'un octet, c'est un autre document : une nouvelle édition des conditions générales est un nouveau document.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `empreinte` | `char(64)` | `9f2c…e41a` (64 caractères hexadécimaux) | SHA-256 du contenu du fichier. |
| `nom_fichier` | `text` | `assureur-a-habitation-2025.pdf` | Nom du fichier quand il est entré dans la base. |
| `taille_octets` | `bigint` | `1843200` | Taille du fichier. |
| `nb_pages` | `integer` | `48` | Nombre de pages du fichier. |
| `producteur` | `text` | `Adobe PDF Library 17.0` | Le logiciel qui a fabriqué le PDF, lu dans le fichier. |
| `createur` | `text` | `Adobe InDesign 20.2 (Macintosh)` | Le logiciel qui a produit le document d'origine, lu dans le fichier. |
| `chiffre` | `boolean` | `false` | Le PDF est protégé (chiffré), par exemple contre la copie. |
| `ajoute_le` | `timestamptz` | `2026-12-02 14:05:00+01` | Date d'entrée dans la base. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `empreinte` : obligatoire, **unique**, exactement 64 caractères hexadécimaux en minuscules (`CHECK (empreinte ~ '^[0-9a-f]{64}$')`).
- `nom_fichier` : obligatoire, avec au moins un caractère visible (`CHECK (nom_fichier ~ '\S')`).
- `taille_octets` : obligatoire, strictement positif.
- `nb_pages` : obligatoire, strictement positif.
- `producteur`, `createur` : facultatifs ; s'ils sont remplis, avec au moins un caractère visible (`CHECK (producteur ~ '\S')`, de même pour `createur`).
- `chiffre` : obligatoire, `false` par défaut.
- `ajoute_le` : obligatoire, vaut par défaut l'heure d'insertion (`DEFAULT now()`).
- **Refusé par la base** (**migration 010**, décision 38) : toute modification et `TRUNCATE`. Toutes les colonnes sont lues dans le fichier ou datées à son entrée : aucune n'a de raison de changer. Une suppression reste permise seulement si aucune lecture, aucune réponse ni aucune inscription au journal `activation` ne s'y rattache (clés étrangères `RESTRICT`). Une valeur fausse se corrige par l'issue de secours (« Une lecture ne change plus »).
- **Ajoutées par la migration 006** : `producteur`, `createur` et `chiffre`.
- **Contrôlé par le code d'insertion** :
  - un producteur ou un créateur vide ou fait d'espaces est enregistré `NULL` ; le caractère nul est retiré (PostgreSQL le refuse dans un `text`) ;
  - si le document est déjà dans la base, une nouvelle lecture qui lit un autre nombre de pages, un autre producteur, un autre créateur ou une autre protection est refusée : c'est le même fichier, il doit se lire pareil.

**Raison des choix.**

- **L'empreinte identifie le document, pas le nom.** Deux fichiers au contenu identique ont la même empreinte : ils ne font qu'un document, même sous deux noms. À l'inverse, un fichier modifié sous le même nom donne une nouvelle empreinte, donc un nouveau document. On ne confond jamais deux éditions des conditions générales.
- **Une clé numérique en plus de l'empreinte.** Les autres tables pointent vers `id`, plus court et plus lisible que 64 caractères. L'empreinte reste la garantie d'unicité.
- **`nom_fichier` est un renseignement, pas une identité.** Il n'est pas unique : un fichier renommé reste le même document, et deux éditions peuvent porter le même nom. Le chemin du fichier n'est pas stocké (décision 26).
- **`char(64)` et un contrôle de format** : une empreinte mal formée (tronquée, en majuscules, d'un autre algorithme) est refusée par la base elle-même.
- **`timestamptz`** (date avec fuseau) : les dates restent justes si la base est hébergée dans un autre fuseau.
- **Pas de contenu dans cette table.** Le texte vient d'une lecture (table suivante), parce qu'il dépend de l'outil qui a lu le fichier.
- **`producteur` et `createur` disent d'où vient le fichier.** Un logiciel de mise en page ou de traitement de texte (InDesign, Word) annonce un PDF natif, un logiciel de numérisation annonce un scan. Ajoutés pour la décision 27, ils restent un indice, affiché dans les messages, jamais une règle : ces champs sont facultatifs et faciles à modifier, et le PDF C montre qu'un fichier fait avec InDesign peut contenir des pages scannées (décision 28).
- **`chiffre` dit si le PDF était protégé.** Un PDF protégé contre la copie ou l'impression s'ouvre sans mot de passe et se lit normalement : il est accepté, avec `chiffre = true`. Un PDF qui exige un mot de passe pour s'ouvrir est refusé, et n'entre donc jamais dans la base.
- **Ni auteur, ni titre, ni sujet, ni mots-clés.** Ce sont des textes libres, écrits par l'auteur du fichier : ils n'aident pas à savoir comment le PDF a été fabriqué, et peuvent contenir le nom d'un assureur ou d'une personne, ce qui irait contre l'anonymisation.

### Table `lecture`

**Rôle.** Une lecture d'un document. Elle se fait en deux passes (décision 28) : la première analyse chaque page et choisit l'outil de chaque bloc ; la seconde lit chaque bloc avec son outil. La lecture garde l'outil de la première passe ; chaque bloc garde celui qui l'a lu (table `bloc`). Un document peut avoir plusieurs lectures, par exemple avec deux versions des règles de la première passe. Les tables `page`, `bloc` et les suivantes sont rattachées à une lecture, pas au document : deux outils ne découpent pas un PDF de la même façon, et chaque découpage reste lié à l'outil qui l'a produit.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `document_id` | `bigint` | `1` | Le document lu. |
| `outil` | `text` | `pymupdf` | L'outil de la première passe, qui analyse les pages et découpe les blocs ; pour une lecture qui ne vient pas d'un outil, ce qui l'a produite (`annotation-humaine`, règle générale des noms). |
| `version_outil` | `text` | `2.2` | Sa version exacte (règle générale des noms). |
| `methode` | `text` | `deux-passes-v1` | Les règles qui ont découpé les blocs, décidé de leur ordre et de leur zone, et choisi l'outil de chaque bloc. |
| `lu_le` | `timestamptz` | `2026-12-02 14:06:12+01` | Date de la lecture. |
| `nb_pages_lues` | `integer` | `48` | Nombre de pages que l'outil a réellement lues. |
| `avec_segments` | `boolean` | `true` | La lecture a produit des segments (mise en forme) pour ses blocs de texte natif. |
| `transaction` | `xid8` | `1234567` | La transaction qui a créé la lecture (**migration 010**, décision 38). Remplie par la base, quelle que soit la valeur fournie. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `document_id` : obligatoire, clé étrangère vers `document(id)`, `ON DELETE RESTRICT`. On ne peut pas supprimer un document qui a des lectures.
- `outil`, `version_outil` : obligatoires, chacun avec la forme de la règle générale des noms, par un `CHECK` (`lecture_outil_forme`, `lecture_version_forme`, migration 014, erreur n° 47) ; il remplace le contrôle « au moins un caractère visible » de la migration 001.
- `methode` : obligatoire, avec au moins un caractère visible.
- `lu_le` : obligatoire, vaut par défaut l'heure d'insertion.
- `nb_pages_lues` : obligatoire, positif ou nul.
- **Ajoutée par la migration 010** : `transaction`.
- `transaction` : obligatoire ; un déclencheur `BEFORE INSERT` y écrit `pg_current_xact_id()`, en remplaçant toute valeur fournie. Comme une lecture ne se modifie plus (décision 31), elle ne change jamais. Elle sert à refuser tout ajout à une lecture déjà enregistrée (décision 38). **Les lectures déjà présentes quand la migration 010 est appliquée reçoivent `0`** au moment où la colonne est ajoutée (un `DEFAULT '0'` posé puis retiré aussitôt, si bien que la colonne reste sans valeur par défaut ; aucun `UPDATE`, donc aucun conflit avec le refus de modifier une lecture) : aucune transaction n'a ce numéro, elles sont closes d'office.
- `avec_segments` : obligatoire, `false` par défaut.
- **Unique : (`id`, `document_id`)** (migration 009) : le journal `activation` s'en sert pour vérifier qu'une lecture inscrite est bien une lecture de son document.
- **Index sur `document_id`** (`CREATE INDEX lecture_document_id ON lecture (document_id);`), selon la règle générale des clés étrangères (voir « Règles générales »). L'unicité ci-dessus commence par `id`, elle ne compte pas.
- **Retirées par la migration 009** : la colonne `active` et l'index `lecture_une_active`. La lecture retenue se lit dans le journal `activation` (vue `lecture_retenue`, décision 32) ; chaque lecture active avant 009 y a reçu une première inscription.
- **Refusé par la base** (décision 31) : toute modification d'une lecture, sans exception ; `TRUNCATE`. La suppression d'une lecture inscrite au journal est refusée par la clé étrangère du journal.
- **Contrôlé par le code d'insertion, pas par la base** (voir « Décisions ») : `nb_pages_lues` ne dépasse pas `document.nb_pages`, et une lecture incomplète n'est jamais inscrite au journal `activation`.
- **Contrôlé par le code d'insertion** : si `avec_segments` est vrai, chaque ligne d'un bloc `natif` a des segments ; s'il est faux, la lecture n'en a aucun. Une ligne d'un bloc `invisible` ou `reconnu` n'a jamais de segments. Tout autre cas est une anomalie.

**Raison des choix.**

- **Plusieurs lectures par document** : on peut comparer deux outils sur le même fichier, ou relire avec une nouvelle version, sans perdre l'ancienne lecture.
- **L'outil de la lecture est celui de la première passe** : c'est lui qui décide du découpage, donc de la forme de toute la lecture. Les outils de la seconde passe peuvent changer d'un bloc à l'autre : ils sont gardés dans `bloc`.
- **`version_outil` obligatoire** : une nouvelle version d'un outil peut lire autrement. Sans la version, on ne saurait pas expliquer pourquoi deux lectures diffèrent.
- **`methode` à côté de l'outil** : un outil comme pdfplumber donne des caractères et leurs positions, mais ni zone (en-tête, corps, pied) ni ordre de lecture. Ce sont des règles du projet qui les décident. Le nom de la méthode (avec sa version) dit quelles règles ont produit les blocs : si on change de règle, les anciennes lectures restent compréhensibles. `methode` décrit aussi la mise en forme : comment `gras` et `italique` ont été obtenus (par exemple, déduits du nom de la police), et comment la couleur a été convertie en `#RRGGBB`. Elle décrit enfin le texte reconnu : comment l'outil de reconnaissance a été appelé, comment son texte a été découpé en lignes, et quel outil a donné la position de ces lignes.
- **`avec_segments` explicite** : sans cette colonne, une lecture qui ne produit pas de segments et une lecture dont les segments ont été perdus se ressembleraient. La colonne dit ce qu'on doit trouver, et le code vérifie qu'on le trouve.
- **`nb_pages_lues` à côté de `document.nb_pages`** : si l'outil s'arrête en route, la différence le montre (`nb_pages_lues < nb_pages`). On repère une lecture incomplète sans relire le texte.
- ~~**`active` et l'index unique partiel**~~ (retirés par la migration 009) : la couche métier doit savoir sans ambiguïté sur quelle lecture elle s'appuie. C'est maintenant la dernière inscription du journal `activation` (une seule par définition) ; zéro lecture retenue reste possible, par exemple pendant qu'on compare deux outils.
- **`ON DELETE RESTRICT` plutôt que `CASCADE`** : supprimer un document ne doit jamais effacer ses lectures, et ce qui en dépend, sans qu'on l'ait voulu.
- **Désactiver plutôt que supprimer** (décision 32) : une ancienne lecture est la trace de ce qu'une ancienne version des règles produisait ; la supprimer effacerait de quoi comparer deux versions. On en retient une autre, par une nouvelle inscription au journal `activation`. Une lecture inscrite au moins une fois a servi : la base refuse de la supprimer. Une lecture ratée, jamais inscrite, peut encore être supprimée.

### Table `page`

**Rôle.** Une page telle qu'une lecture l'a vue. La page appartient à la lecture, pas au document : deux outils peuvent mesurer ou découper une même page différemment.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `lecture_id` | `bigint` | `1` | La lecture qui a produit cette page. |
| `numero` | `integer` | `12` | Numéro de la page dans le fichier, à partir de 1. |
| `largeur` | `double precision` | `595.28` | Largeur en points PDF (1 point = 1/72 de pouce ; A4 = 595,28 × 841,89). |
| `hauteur` | `double precision` | `841.89` | Hauteur en points PDF. |
| `rotation` | `integer` | `0` | Rotation de la page déclarée dans le PDF, en degrés : 0, 90, 180 ou 270. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `lecture_id` : obligatoire, clé étrangère vers `lecture(id)`, `ON DELETE CASCADE`.
- `numero` : obligatoire, au moins 1.
- `largeur`, `hauteur` : obligatoires, strictement positives.
- `rotation` : obligatoire, `0` par défaut, `CHECK (rotation IN (0, 90, 180, 270))`.
- **Unique : (`lecture_id`, `numero`)**. Une lecture ne voit qu'une fois chaque page.
- **Unique : (`id`, `lecture_id`)** (migration 013) : visée par les clés qui tiennent la lecture (« Une lecture ne vise qu'elle-même (migration 013) »).
- **Unique : (`id`, `lecture_id`, `numero`)** (migration 014) : visée par `bloc_numero_de_sa_page`, qui donne à chaque bloc le numéro de sa page (« Une réponse ne sert qu'à son appel (migration 014) »).
- **Contrôlé par le code d'insertion** : `numero` ne dépasse pas `document.nb_pages`, et le nombre de pages d'une lecture vaut `lecture.nb_pages_lues`.

**Raison des choix.**

- **Le numéro du fichier, pas celui imprimé** : le numéro imprimé en pied de page (« 7/32 ») peut différer, ou manquer. Le numéro du fichier est sans ambiguïté ; le numéro imprimé, s'il sert, sera lu dans un bloc.
- **Les dimensions dans la page** : elles donnent l'échelle des coordonnées des blocs. Une page peut être en paysage au milieu d'un document en portrait.
- **`double precision`** : les dimensions PDF sont rarement entières (595,28).
- **La rotation** : une page peut être enregistrée en portrait et affichée tournée. Sans la rotation, on ne saurait pas dans quel sens lire les coordonnées. **Convention** : `largeur`, `hauteur` et les coordonnées des blocs sont celles de la page telle qu'elle s'affiche, après rotation ; `rotation` garde la trace de ce que le fichier déclarait.
- **Unicité (`lecture_id`, `numero`)** : sans elle, une page lue deux fois par erreur passerait inaperçue.
- **`ON DELETE CASCADE`** : les pages font partie de la lecture ; supprimer une lecture fautive les efface avec elle. La protection viendra des tables métier, qui pointeront vers la couche document avec `RESTRICT` (voir « Décisions »).

### Table `bloc`

**Rôle.** Une zone rectangulaire d'une page, d'un seul type physique : du texte, une image ou un tableau. Le bloc décrit la forme, pas le sens : un bloc de texte n'est ni une garantie ni une exclusion, ce rôle appartient à la couche métier. Le texte d'un bloc `texte` est porté par la table `ligne`, celui d'un bloc `tableau` par la table `cellule`. Chaque bloc est lu par un seul outil, choisi par la première passe de la lecture (décision 28), et dit d'où vient son texte.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `page_id` | `bigint` | `12` | La page qui contient le bloc. |
| `lecture_id` | `bigint` | `1` | La lecture du bloc : celle de sa page. |
| `document_id` | `bigint` | `1` | Le document du bloc : celui de sa lecture. |
| `numero_page` | `integer` | `12` | Le numéro de la page du bloc dans le fichier : celui de sa page. |
| `ordre` | `integer` | `3` | Rang du bloc dans l'ordre de lecture de la page, à partir de 1. |
| `type_bloc` | `text` | `texte` | `texte`, `image` ou `tableau`. |
| `regle_aiguillage` | `text` | `cadre-puces-texte` | La branche de la règle d'aiguillage qui a décidé du type du bloc (et donc de l'outil de la seconde passe). |
| `zone` | `text` | `corps` | `en_tete`, `corps` ou `pied`. |
| `outil` | `text` | `pymupdf` | L'outil qui a lu le bloc, à la seconde passe. |
| `version_outil` | `text` | `2.2` | Sa version exacte. |
| `source_texte` | `text` | `natif` | D'où vient le texte du bloc : `natif`, `invisible` ou `reconnu` ; vide pour un bloc `image`. |
| `reponse_outil_id` | `bigint` | `4` | La réponse de l'outil de reconnaissance dont le bloc est tiré ; vide si le bloc n'est pas `reconnu`. |
| `vise_une_retenue` | `boolean` | `true` | Toujours vrai, calculé par la base : la valeur que la clé de `reponse_outil_id` compare à `reponse_outil.retenue`. |
| `x0`, `y0` | `double precision` | `56.7`, `102.4` | Coin haut gauche du rectangle, en points PDF. |
| `x1`, `y1` | `double precision` | `538.6`, `180.0` | Coin bas droit du rectangle, en points PDF. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `page_id` : obligatoire, clé étrangère vers `page(id)`, `ON DELETE CASCADE`, composée avec `lecture_id` (`bloc_page_id_meme_lecture`, « Une lecture ne vise qu'elle-même (migration 013) ») ; une seconde clé vers `page`, composée avec `lecture_id` et `numero_page` (`bloc_numero_de_sa_page`, migration 014), avec la même action à la suppression.
- `lecture_id` : obligatoire ; écrite par le code d'insertion, toujours celle de la page ; clé étrangère vers `lecture(id)`, composée avec `document_id` (`bloc_document_de_sa_lecture`, migration 014), vérifiée en fin de transaction (`DEFERRABLE INITIALLY DEFERRED`), sans option de suppression : un bloc part avec sa page, par le seul chemin lecture → page → bloc (erreur n° 53).
- **Ajoutée par la migration 013** : `lecture_id`.
- **Unique : (`id`, `lecture_id`)** et **Unique : (`id`, `page_id`, `lecture_id`)** (migration 013) : visées par les clés composées des cellules, des lignes et des contrôles.
- `document_id`, `numero_page` : obligatoires ; écrits par le code d'insertion, toujours ceux de la lecture et de la page du bloc, et tenus par les clés `bloc_document_de_sa_lecture` et `bloc_numero_de_sa_page`.
- `vise_une_retenue` : obligatoire ; colonne calculée `GENERATED ALWAYS AS (true) STORED`, que personne ne peut écrire (`428C9`).
- **Ajoutées par la migration 014** : `document_id`, `numero_page` et `vise_une_retenue`. Les blocs enregistrés avant elle reçoivent le document de leur lecture et le numéro de leur page (« Une réponse ne sert qu'à son appel (migration 014) »).
- **Index sur `lecture_id`** (`CREATE INDEX bloc_lecture_id ON bloc (lecture_id);`, migration 014), selon la règle générale des clés étrangères : les unicités ci-dessus commencent par `id`, elles ne comptent pas.
- `ordre` : obligatoire, au moins 1.
- `type_bloc` : obligatoire, `CHECK (type_bloc IN ('texte', 'image', 'tableau'))`.
- `zone` : obligatoire, `CHECK (zone IN ('en_tete', 'corps', 'pied'))`.
- `outil`, `version_outil` : obligatoires, chacun avec la forme de la règle générale des noms, par un `CHECK` (`bloc_outil_forme`, `bloc_version_forme`, migration 014, erreur n° 47) ; il remplace le contrôle « au moins un caractère visible » de la migration 007.
- `source_texte` : facultatif ; s'il est rempli, `CHECK (source_texte IN ('natif', 'invisible', 'reconnu'))`.
- **Une image n'a pas de source de texte, tout autre bloc en a une** : `CHECK ((type_bloc = 'image') = (source_texte IS NULL))`.
- `reponse_outil_id` : facultatif, clé étrangère vers `reponse_outil(id)`, composée (`bloc_reponse_de_sa_page`, migration 014, erreur n° 41) : (`reponse_outil_id`, `document_id`, `numero_page`, `outil`, `version_outil`, `vise_une_retenue`) vise (`id`, `document_id`, `numero_page`, `outil`, `version_outil`, `retenue`) de `reponse_outil`. Un bloc reconnu ne cite donc qu'une réponse retenue de son document, de sa page et de son outil.
- **Un bloc reconnu dit de quelle réponse il vient, et lui seul** : `CONSTRAINT bloc_reconnu_a_sa_reponse CHECK ((source_texte IS NOT DISTINCT FROM 'reconnu') = (reponse_outil_id IS NOT NULL))`.
- **Index sur `reponse_outil_id`** (`CREATE INDEX bloc_reponse_outil_id ON bloc (reponse_outil_id);`), selon la règle générale des clés étrangères.
- `regle_aiguillage` : obligatoire, sans valeur par défaut, avec au moins un caractère visible.
- **Ajoutée par la migration 009** : `regle_aiguillage`. Les blocs enregistrés avant elle reçoivent `avant-aiguillage` : ils ont été découpés avant que la règle existe.
- **Ajoutée par la migration 008** : `reponse_outil_id`.
- **Ajoutées par la migration 007** : `outil`, `version_outil` et `source_texte`. Les blocs enregistrés avant elle reçoivent l'outil et la version de leur lecture, et la source `natif` (rien pour une image) : jusque-là, seuls les PDF natifs étaient acceptés (décision 27).
- `x0`, `y0`, `x1`, `y1` : obligatoires, positifs ou nuls, avec `x0 <= x1` et `y0 <= y1`.
- **Unique : (`page_id`, `ordre`)**. Deux blocs d'une page n'ont pas le même rang.
- **Contrôlé par le code d'insertion** :
  - le rectangle tient dans la page (`x1 <= largeur`, `y1 <= hauteur`) ;
  - parmi les réponses retenues de sa page et de son outil, la réponse d'un bloc reconnu est celle de l'image et des réglages de l'appel fait pour cette lecture : la base ne connaît pas l'image d'un bloc.
- **Tenu par la base** (migration 014, `bloc_reponse_de_sa_page`) : la réponse d'un bloc reconnu est une réponse retenue (sans `erreur` ni `doublon_de`), du même document et du même numéro de page que le bloc, et de l'outil du bloc (même `outil`, même `version_outil`). Jusqu'à la 014, c'était au code de le garantir (erreur n° 41).

**Raison des choix.**

- **Types physiques uniquement** : `texte`, `image`, `tableau` se constatent sans comprendre le contrat. Un titre, une définition ou une exclusion sont des interprétations : elles iront dans la couche métier, qui pourra se tromper sans abîmer la couche document.
- **Le contenu selon le type** : le texte d'un bloc `texte` est dans la table `ligne` ; le contenu d'un bloc `tableau` est dans la table `cellule` ; un bloc `image` n'a pas de contenu enregistré, seulement sa place sur la page.
- **L'ordre de lecture** : sur une page en deux colonnes, l'ordre de haut en bas ne suffit pas. `ordre` garde l'ordre retenu par la lecture.
- **La zone** : séparer l'en-tête et le pied de page du corps évite de mêler « Conditions générales – page 7 » au texte d'une clause. La façon de décider la zone et l'ordre est notée dans `lecture.methode`.
- **Origine en haut à gauche, y vers le bas** : c'est la convention de pdfplumber, et celle de la lecture humaine. Le format PDF lui-même met l'origine en bas à gauche ; la convention est donc écrite ici, pour qu'aucun outil ne l'inverse en silence.
- **Un outil par bloc** : un PDF peut mêler des pages natives et des pages scannées (décision 28). Chaque bloc garde l'outil qui l'a lu ; deux blocs d'une même page peuvent avoir été lus par deux outils.
- **`source_texte` à côté de `type_bloc`** : le type dit ce que le bloc contient (du texte, une image, un tableau), la source dit d'où vient ce texte :

    | Source | Sens |
    |---|---|
    | `natif` | le texte visible du PDF, tel quel |
    | `invisible` | une couche de texte invisible déjà présente dans le PDF : la reconnaissance faite par quelqu'un d'autre |
    | `reconnu` | une reconnaissance de caractères faite par nous, sur l'image de la page |

  Une page scannée et reconnue donne donc des blocs `texte` de source `reconnu`. Seul un texte `natif` est le texte du PDF lui-même ; les deux autres sont ce qu'un outil a cru y lire. La confiance qu'on accorde à une information viendra plus tard de cette source : elle n'est pas stockée.
- **`reponse_outil_id`** : d'un bloc reconnu, on remonte directement à la réponse exacte de l'outil, donc à son Markdown, à ses scores et à ses réglages. Pas de `ON DELETE` sur la clé composée `bloc_reponse_de_sa_page` : supprimer une lecture efface ses blocs, mais laisse les réponses, rattachées au document ; on ne peut pas supprimer une réponse dont un bloc est encore tiré.
- **Pas de valeur par défaut** : chaque bloc doit dire qui l'a lu. Un oubli est refusé par la base, au lieu d'être rempli en silence.
- **`regle_aiguillage` : la branche, pas la version** (décision 33). La version de la règle vaut pour toute la lecture : elle est notée une fois, dans `lecture.methode`. Ce qui change d'un bloc à l'autre, c'est la branche qui a tranché (« cadre à deux colonnes rempli de puces → texte »). Quand on mesure l'erreur d'aiguillage, on voit ainsi quelle branche se trompe. La liste des branches et leur sens sont dans le code de la règle, versionné (décision 36) ; la base garde le nom, pas le contenu. Obligatoire et sans valeur par défaut, comme `outil` : la base garantit que chaque bloc dit par quelle branche il a été aiguillé.
- **`CHECK` plutôt qu'un type énuméré** : ajouter une valeur à un `CHECK` est simple. Modifier un type énuméré PostgreSQL l'est moins.

### Table `reponse_outil`

**Rôle.** Un appel à un outil de reconnaissance (PaddleOCR-VL, Mistral OCR) pour une page d'un document, avec sa réponse gardée **telle que reçue**, à part des lignes qu'on en tire. **Chaque tentative est une ligne**, réussie ou non, et rien n'est jamais remplacé : chaque outil essayé par la cascade (décision 28) y laisse sa trace. La table est aussi le cache qui évite de payer deux fois : une lecture réutilise la réponse réussie d'un appel identique, au lieu de relancer l'outil. PyMuPDF n'y figure pas : sa source est le PDF lui-même, qu'on peut toujours relire.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `document_id` | `bigint` | `1` | Le document dont une page a été reconnue. |
| `numero_page` | `integer` | `4` | Le numéro de cette page dans le fichier, à partir de 1 (comme `page.numero`). |
| `outil` | `text` | `paddleocr-vl` | L'outil qui a répondu. |
| `version_outil` | `text` | `3.7.0` | Sa version exacte : ce qui suit la famille dans le nom exact (règle générale des noms), par exemple `3.7.0`, ou `2505` pour le modèle `mistral-ocr-2505`. |
| `reglages` | `jsonb` | `{"dpi": 200, "lang": "fr"}` | Les réglages de l'appel, sous forme normalisée : pour un outil local, ce qui s'écarte des valeurs par défaut de sa version ; pour un service distant, chaque paramètre envoyé (voir les contrôles). |
| `materiel` | `text` | `gpu` | Où l'outil a tourné : `cpu`, `gpu` (sur la machine d'ingestion) ou `api` (service distant). |
| `empreinte_image` | `char(64)` | `5b1e…` | SHA-256 de l'image de la page donnée à l'outil. |
| `contenu` | `text` | `{"pages": […]}` | La réponse exacte de l'outil, sans rien changer : blocs, rectangles, scores, Markdown ; vide si l'appel a échoué. C'est la réponse entière, jamais le seul texte : une page blanche reconnue a un contenu (un JSON sans bloc) et un Markdown vide. |
| `markdown` | `text` | `## Article 4…` | Le Markdown de la page, tel que l'outil le rend ; vide si l'outil n'en rend pas. |
| `erreur` | `text` | `délai dépassé (120 s)` | Le message d'un appel qui a échoué ; vide si l'outil a répondu. |
| `doublon_de` | `bigint` | `12` | Pour une réussite payée alors qu'une réponse réussie existait déjà pour le même appel : la réponse retenue. Vide sinon. |
| `retenue` | `boolean` | `true` | Calculé par la base : vrai pour la réponse retenue de son appel (une réussite qui n'est pas un doublon). |
| `vise_une_retenue` | `boolean` | `true` | Toujours vrai, calculé par la base : la valeur que la clé de `doublon_de` compare à `retenue`. |
| `duree_ms` | `integer` | `48200` | Le temps de l'appel, en millisecondes. |
| `prix` | `numeric` | `0.004` | Le prix de l'appel, en dollars US (la monnaie de facturation de Mistral) ; `0` pour un outil local. |
| `pages_facturees` | `integer` | `1` | Le nombre de pages que le service déclare avoir facturées ; vide pour un outil local. |
| `empreinte` | `char(64)` | `9f2c…` | SHA-256 de `contenu`, en hexadécimal minuscule ; vide si l'appel a échoué. |
| `recue_le` | `timestamptz` | `2026-12-02 14:06:12+01` | Date de la réponse. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `document_id` : obligatoire, clé étrangère vers `document(id)`, `ON DELETE RESTRICT`.
- `numero_page` : obligatoire, au moins 1.
- `outil`, `version_outil` : obligatoires, chacun avec la forme de la règle générale des noms, par un `CHECK` (`reponse_outil_outil_forme`, `reponse_outil_version_forme`, migration 014, erreur n° 47) ; il remplace le contrôle « au moins un caractère visible » de la migration 008.
- `reglages` : obligatoire, sans valeur par défaut ; `CHECK (jsonb_typeof(reglages) = 'object')` ; aucune valeur `null`, à aucune profondeur, ni dans un objet ni dans une liste : `CONSTRAINT reponse_outil_reglages_sans_null CHECK (NOT jsonb_path_exists(reglages, 'strict $.** ? (@ == null)'))` (migration 014, erreur n° 44), qui remplace `CHECK (reglages = jsonb_strip_nulls(reglages))`, aveugle à un `null` dans une liste ; 1024 octets au plus, en taille binaire avant compression, mesurés sur la valeur refaite : `CONSTRAINT reponse_outil_reglages_taille CHECK (pg_column_size(reglages::text::jsonb) <= 1024)` (migration 014, erreurs n° 51 et 52).
- `materiel` : obligatoire, `CHECK (materiel IN ('cpu', 'gpu', 'api'))`.
- `empreinte_image` : obligatoire, `CHECK (empreinte_image ~ '^[0-9a-f]{64}$')`.
- `contenu` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `markdown` : facultatif.
- `erreur` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `doublon_de` : facultatif, clé étrangère vers `reponse_outil(id)`, composée (`reponse_outil_doublon_de_meme_appel`, migration 014, erreur n° 45) : (`doublon_de`, `document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil`, `reglages`, `vise_une_retenue`) vise (`id`, `document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil`, `reglages`, `retenue`). Un doublon ne vise donc que la réponse retenue de son propre appel.
- `retenue` : obligatoire ; colonne calculée `GENERATED ALWAYS AS (erreur IS NULL AND doublon_de IS NULL) STORED`, que personne ne peut écrire (`428C9`).
- `vise_une_retenue` : obligatoire ; colonne calculée `GENERATED ALWAYS AS (true) STORED`, que personne ne peut écrire.
- **Ajoutées par la migration 014** : `retenue` et `vise_une_retenue` (« Une réponse ne sert qu'à son appel (migration 014) »).
- **Unique : (`id`, `document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil`, `reglages`, `retenue`)** (`reponse_outil_cle_d_appel`) et **Unique : (`id`, `document_id`, `numero_page`, `outil`, `version_outil`, `retenue`)** (`reponse_outil_cle_de_page`), migration 014 : visées par les clés de `doublon_de` et de `bloc.reponse_outil_id`. Elles commencent par `id`, déjà unique : elles n'interdisent rien de plus.
- **Un doublon est une réussite** : `CONSTRAINT reponse_outil_doublon_reussi CHECK (doublon_de IS NULL OR contenu IS NOT NULL)` ; **jamais de lui-même** : `CONSTRAINT reponse_outil_doublon_d_une_autre CHECK (doublon_de <> id)`.
- **Une réponse ou une erreur, jamais les deux** : `CHECK ((contenu IS NULL) <> (erreur IS NULL))`.
- **Un Markdown seulement avec une réponse** : `CHECK (markdown IS NULL OR contenu IS NOT NULL)`.
- `duree_ms` : obligatoire, positif ou nul.
- `prix` : obligatoire, positif ou nul et fini (`CHECK (prix >= 0 AND prix < 'Infinity')`).
- `pages_facturees` : facultatif ; s'il est rempli, positif ou nul.
- `empreinte` : facultatif ; s'il est rempli, `CHECK (empreinte ~ '^[0-9a-f]{64}$')`.
- **L'empreinte va avec le contenu** : `CHECK ((empreinte IS NULL) = (contenu IS NULL))`.
- `recue_le` : obligatoire, vaut par défaut l'heure d'insertion.
- **Une seule réponse réussie pour un même appel** (le verrou « ne jamais payer deux fois ») : index unique partiel `CREATE UNIQUE INDEX reponse_outil_une_reussie ON reponse_outil (document_id, numero_page, empreinte_image, outil, version_outil, reglages) WHERE erreur IS NULL AND doublon_de IS NULL;`. Les échecs et les doublons n'y sont pas soumis : on peut réessayer après une erreur, jamais après un succès ; une seconde réussite payée quand même est gardée comme doublon.
- **Refusé par la base** (**migration 010**, décision 38) : toute modification, toute suppression, `TRUNCATE`. Ce sont les réponses payées : elles restent telles que reçues, pour toujours.
- **Index sur `document_id`** (`CREATE INDEX reponse_outil_document_id ON reponse_outil (document_id);`), selon la règle générale des clés étrangères : l'index partiel ci-dessus ne compte pas. De même sur `doublon_de` (`CREATE INDEX reponse_outil_doublon_de ON reponse_outil (doublon_de);`).
- **Contrôlé par le code d'insertion** :
  - `numero_page` ne dépasse pas `document.nb_pages` ;
  - `empreinte` est le SHA-256 de `contenu`, et `empreinte_image` celui de l'image donnée à l'outil ;
  - `markdown` est recopié de la réponse tel quel, sans retouche ;
  - avant tout appel, le code cherche une réponse réussie pour le même appel, et la réutilise : l'index refuserait d'en enregistrer une seconde ;
  - **refaire une lecture réutilise les réponses déjà payées, sans nouvel appel**, quand l'appel est le même (page, image, outil, version, réglages) ; une autre version ou d'autres réglages font un nouvel appel, payé. La base seule ne le garantit pas : son index refuse d'enregistrer une seconde réussite, mais l'appel a déjà été payé. **À garantir par le code de l'étape 9**, qui n'existe pas encore (10 déc. 2026) ; critère d'acceptation écrit d'avance : un test refait une lecture interrompue avec un faux service qui compte ses appels, et doit en compter zéro pour les pages déjà reconnues ;
  - **jamais `INSERT … ON CONFLICT` sur `reponse_outil`** (erreur n° 46) : une réussite refusée par `reponse_outil_une_reussie` (`23505`) est enregistrée comme doublon de la réponse retenue, jamais écartée en silence ;
  - `outil` et `version_outil` viennent d'une seule source du code, jamais d'un texte libre (erreur n° 47) : la base tient leur forme, pas leur exactitude ;
  - chaque réponse, réussie ou non, est enregistrée **tout de suite après l'appel, dans sa propre transaction**, avant la lecture qui s'en servira ; elle crée le document s'il n'est pas encore dans la base. À l'enregistrement de la lecture, chaque bloc `reconnu` retrouve sa réponse par la clé du verrou ; une réponse introuvable refuse la lecture ;
  - `reglages` passe toujours par une seule fonction de normalisation. **Pour un outil local, elle ne garde que ce qui s'écarte des valeurs par défaut de la version installée** : ces valeurs par défaut sont lues dans l'outil lui-même, et une valeur égale à la valeur par défaut est retirée ; `{}` veut dire « toutes les valeurs par défaut de cette version », sans ambiguïté puisque la version est dans la clé. **Pour un service distant** (Mistral OCR), dont les valeurs par défaut ne sont pas publiées et peuvent changer sans changement de version, elle écrit chaque paramètre envoyé, et le code n'en laisse aucun au défaut du service. Dans les deux cas, elle vérifie le type de chaque réglage d'après la liste propre à l'outil (une clé inconnue ou un mauvais type est refusé) ; elle met les textes sous la forme Unicode NFC ; elle n'écrit aucune valeur `null` (une clé est présente avec sa valeur, ou absente) ; **elle vérifie la borne de taille avant l'appel** : des réglages trop gros sont refusés sans rien payer. Un test vérifie que deux réglages qui ne diffèrent que par l'écriture donnent le même `jsonb`. Mesure du 18 déc. 2026 (taille binaire, `pg_column_size`) : les options complètes de Docling 2.159.1 (`PdfPipelineOptions`) font 4380 octets, leurs seuls écarts dans un cas courant 80 ; PyMuPDF 2.2, en entier, 195 ; les neuf paramètres d'un appel à Mistral OCR 259 ; Tesseract non mesuré (phase 2).
- **Tenu par la base** (migration 014, `reponse_outil_doublon_de_meme_appel`) : `doublon_de` désigne une réponse retenue (réussie, elle-même sans `doublon_de`) du même appel : même `document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil` et `reglages`. Jusqu'à la 014, c'était au code de le garantir (erreur n° 45).
- **Limite acceptée** (décision 40, erreur n° 49) : `recue_le` et `id` (par `OVERRIDING SYSTEM VALUE`) acceptent une valeur imposée exprès par celui qui écrit. La base ne s'en défend pas : seul le code d'insertion écrit dans cette table.

**Raison des choix.**

- **La réponse exacte, à part** : les lignes, leurs positions et leur texte sont tirés de cette réponse par des règles du projet (notées dans `lecture.methode`). Si une règle change, on refait les lignes à partir de la réponse gardée, sans relancer l'outil, et sans repayer Mistral. C'est aussi la preuve de ce que l'outil a lu.
- **`contenu` en `text`, pas en `jsonb`** : `jsonb` réordonne les clés et retire les espaces. `text` garde la réponse octet pour octet, et l'empreinte reste vérifiable.
- **`markdown` à part, même quand il est aussi dans `contenu`** : PaddleOCR-VL rend son Markdown à côté de son JSON, Mistral OCR dedans. La colonne donne le Markdown au même endroit pour tous les outils. Ses titres, son gras et ses listes sont une information de lecture, qu'on garde telle que lue.
- **`reglages` en `jsonb`** : les réglages diffèrent d'un outil à l'autre ; ce sont nos propres valeurs, qu'on lit par clé, pas une réponse à garder octet pour octet. Deux réglages différents peuvent donner deux textes différents : sans eux, on ne pourrait pas expliquer l'écart.
- **La forme des réglages est garantie par `jsonb`, leur sens par le code.** Vérifié sur PostgreSQL 18 : pour `jsonb`, l'ordre des clés, les espaces, une clé en double (la dernière valeur l'emporte) et l'écriture d'un nombre (`200`, `200.0`, `2e2`) ne changent rien ; deux réglages écrits différemment sont égaux, et le verrou n'est pas trompé. Mais `jsonb` distingue `200` de `"200"`, `true` de `"true"`, une valeur `null` d'une clé absente, `{}` de `{"dpi": 200}`, et un « ç » composé d'un « ç » décomposé. Ces écarts de sens ne se voient pas dans l'écriture : c'est la fonction de normalisation du code d'insertion qui les empêche (elle retire notamment une valeur égale à la valeur par défaut de la version, si bien que `{}` et `{"dpi": 200}` ne désignent jamais le même appel d'un outil local), et deux `CHECK` de la base qui en vérifient une partie (un objet, sans `null`).
- **La taille bornée** (migration 014, erreur n° 51). Les réglages entrent dans le verrou et dans la clé `reponse_outil_cle_d_appel`. Une entrée d'index B-tree est limitée à 2704 octets : sans borne, des réglages trop gros sont refusés par un `54000` dont l'issue dépend de la compression, après l'appel payé. La borne de 1024 octets porte sur la taille binaire, avant compression : la taille du texte ne suffit pas (250 petits nombres font 757 octets en texte, 3024 en binaire). Avec `outil` et `version_outil` de 64 caractères au plus, une entrée d'index reste sous la limite. La mesure porte sur la valeur refaite (`reglages::text::jsonb`), qui n'est jamais compressée, et non sur la valeur telle qu'elle arrive : lue dans une table où elle est rangée compressée (`INSERT … SELECT`), elle arriverait compressée, passerait la borne, puis ferait échouer la restauration de la sauvegarde (erreur n° 52, vérification n° 14). Ainsi l'ajout direct, `INSERT … SELECT`, `COPY` et la restauration donnent la même réponse (critère R15), et une ligne acceptée se restaure toujours. Une empreinte des réglages a été écartée (décision 43) : celle du texte affaiblirait le verrou (`200` et `200.0`), et celle de PostgreSQL n'est pas garantie d'une version à l'autre.
- **Pas de valeur par défaut** : un appel enregistré sans ses réglages passerait pour un appel « sans réglage » ; sa réponse ne pourrait plus être retrouvée ni comparée. Un oubli est refusé, comme pour `bloc.outil`.
- **`duree_ms` et `prix`** : la cascade passe du plus simple au plus lourd ; le temps et le prix réels de chaque outil disent ce que coûte une lecture, et vérifient les estimations annoncées avant un envoi à Mistral.
- **`numeric` pour le prix** : un prix ne doit pas subir les arrondis d'un nombre à virgule flottante.
- **`materiel`** : une même page prend environ une minute pour PP-OCR sur le processeur de la machine d'ingestion, et bien moins sur sa carte graphique. Sans le matériel, deux durées ne se comparent pas.
- **`empreinte_image`** : elle prouve que deux outils ont lu la même image (même page, même résolution). Elle est dans la clé du verrou : si le rendu de la page change (une nouvelle version de PyMuPDF dessine autrement), l'image n'est plus la même, et c'est un autre appel, pas une réponse à réutiliser par erreur.
- **`pages_facturees`** : ce que le service dit avoir facturé (pour Mistral, `usage_info`) ; il vérifie `prix`, calculé par nous.
- **`erreur`** : un appel qui échoue (délai dépassé, refus du service) fait aussi passer à l'outil suivant de la cascade ; il doit laisser une trace, avec sa durée et son prix éventuel.
- **Une page blanche est une réussite** : l'outil a répondu, et l'on a payé. Son contenu est la réponse entière (un JSON sans bloc), son Markdown est vide : `markdown` n'exige pas de caractère visible. Seule une réponse de zéro octet est une erreur (« réponse vide du service »).
- **`doublon_de` plutôt qu'une erreur** : si deux ingestions paient le même appel en même temps, le verrou refuse la seconde réussite. La perdre ferait disparaître son prix ; la ranger dans `erreur` fausserait la cascade (qui lit une erreur comme « l'outil a échoué » et passerait à l'outil suivant) et les comptes d'échecs, et perdrait son contenu. Marquée doublon, elle garde contenu, durée et prix, hors du verrou ; ses deux réponses mesurent au passage la stabilité de l'outil. Si les doublons deviennent fréquents, on les évitera par un verrou posé avant l'appel (`pg_advisory_lock` sur la clé de l'appel).
- **Toutes les tentatives gardées, sans rien remplacer** : un appel payant qui échoue peut être facturé quand même, et une page qui fait toujours échouer un outil se voit en comptant ses lignes en erreur. Le `prix` des échecs compte dans ce qu'une lecture a coûté.
- **Le verrou est dans la base, pas dans le code** : l'index unique partiel garantit qu'on ne garde qu'une réponse réussie pour un même appel. Deux appels avec des réglages différents ne sont pas le même appel : `reglages` est dans la clé, toujours sous forme normalisée (voir plus haut).
- **Rattachée au document, pas à la page d'une lecture** : une réponse payée survit à la suppression d'une lecture, et chaque nouvelle lecture du document la réutilise. La base est le cache ; il n'y en a pas d'autre. `ON DELETE RESTRICT`, comme `lecture` : on ne supprime pas sans le vouloir ce qu'on a payé.
- **Enregistrée tout de suite, pas avec la lecture** : une lecture s'écrit en entier ou pas du tout. Si les réponses en faisaient partie, une lecture refusée effacerait ce qui a déjà été payé, et la relecture le repaierait. La règle devient : une lecture refusée ne laisse rien d'elle-même ; les réponses d'outil déjà enregistrées restent, et le document qui les porte aussi. Un document qui n'a que des réponses, sans lecture, n'est donc pas un orphelin : il porte ce qu'on a payé.
- **Le verrou par page de document, pas par image seule** : une page identique dans deux documents (une couverture commune à deux éditions) serait payée deux fois, quelques dixièmes de centime ; en échange, chaque réponse et chaque échec appartiennent à une page précise d'un document précis. Si des éditions partagent un jour beaucoup de pages, on élargira le verrou par une nouvelle migration.

### Table `ligne`

**Rôle.** Une ligne de texte telle que lue, à l'intérieur d'un bloc. **C'est l'unité qu'on cite** : quand le système justifie une réponse, il renvoie à des lignes, et l'expert peut les retrouver sur la page.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `bloc_id` | `bigint` | `3` | Le bloc qui contient la ligne. |
| `page_id` | `bigint` | `12` | La page de la ligne : celle de son bloc. |
| `lecture_id` | `bigint` | `1` | La lecture de la ligne : celle de son bloc. |
| `rang` | `integer` | `2` | Rang de la ligne dans son bloc, à partir de 1. |
| `texte` | `text` | `Sont exclus les dommages résul-` | Le texte brut, exactement tel que lu ; pour un texte `reconnu`, sans les marques de Markdown. |
| `x0`, `y0` | `double precision` | `56.7`, `118.2` | Coin haut gauche, en points, sur la page affichée. Exact pour un texte `natif` (voir plus bas). |
| `x1`, `y1` | `double precision` | `512.3`, `129.8` | Coin bas droit, en points, sur la page affichée. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `bloc_id` : obligatoire, clé étrangère vers `bloc(id)`, `ON DELETE CASCADE`, composée avec `page_id` et `lecture_id` (`ligne_bloc_id_meme_page`, « Une lecture ne vise qu'elle-même (migration 013) »).
- `page_id`, `lecture_id` : obligatoires ; écrites par le code d'insertion, toujours celles du bloc.
- **Ajoutées par la migration 013** : `page_id` et `lecture_id`.
- **Unique : (`id`, `lecture_id`)** et **Unique : (`id`, `page_id`)** (migration 013) : visées par les clés composées des renvois, des entrées du sommaire, des contrôles et de la ligne du titre d'une section.
- `rang` : obligatoire, au moins 1.
- **Unique : (`bloc_id`, `rang`)**.
- `texte` : obligatoire, avec au moins un caractère visible (`CHECK (texte ~ '\S')`). Une ligne vide n'est pas enregistrée.
- `x0`, `y0`, `x1`, `y1` : obligatoires, positifs ou nuls, `x0 <= x1` et `y0 <= y1`.
- **Contrôlé par le code d'insertion** :
  - les rangs d'un bloc se suivent sans trou (1, 2, 3…) ;
  - la ligne tient dans le rectangle de son bloc ;
  - seul un bloc de type `texte` contient des lignes ;
  - la ligne d'un bloc `reconnu` qu'on n'a pas pu rapprocher d'une ligne de l'outil de position prend le rectangle de son bloc, et elle est signalée.

**Raison des choix.**

- **La ligne comme unité de citation** : c'est ce qu'un expert voit et peut pointer du doigt (« page 12, 3e ligne de l'article 4 »). Un mot serait trop petit pour porter un sens ; un bloc, trop gros pour une citation précise.
- **Le texte exactement tel que lu, sans correction** : la citation doit être vérifiable mot pour mot contre le PDF. Les mots coupés en fin de ligne (« résul- / tant ») sont recollés plus tard, dans la couche métier. Si une correction est fausse, la couche document reste juste. Pour la même raison, les ligatures (« ﬁ ») et les espaces sont gardés tels que l'outil les rend.
- **Pas de lignes vides** : elles n'ont rien à citer. L'espace qu'elles occupaient reste visible dans l'écart entre les coordonnées des lignes voisines.
- **Rang sans trou** : « la 3e ligne du bloc » doit toujours désigner la même ligne. Une contrainte `CHECK` ne peut pas vérifier une suite d'enregistrements : c'est le code qui la contrôle.
- **La position d'une ligne reconnue vient d'un second outil.** Un outil de reconnaissance comme Mistral OCR ou PaddleOCR-VL rend le texte et un rectangle par bloc (paragraphe, titre…), pas par ligne. Les lignes et leurs positions viennent d'un outil gratuit qui repère les lignes sur l'image (ou de la couche invisible du PDF, quand elle existe) ; le texte de Mistral y est rapproché mot à mot. Cet outil est noté dans `lecture.methode`. Quand le rapprochement échoue, la ligne garde le rectangle de son bloc : elle reste citable, à l'endroit près.
- **Coordonnées sur la page, pas dans le bloc** : toutes les positions de la base utilisent le même repère, la page affichée, et peuvent se comparer directement.

### Vue `ligne_numerotee`

**Rôle.** Donner à chaque ligne du corps son numéro dans la page, sans le stocker : on ne stocke pas ce qu'on peut calculer.

```sql
CREATE VIEW ligne_numerotee AS
SELECT l.id   AS ligne_id,
       p.lecture_id,
       p.numero AS page,
       row_number() OVER (PARTITION BY p.id ORDER BY b.ordre, l.rang) AS numero_dans_page,
       l.texte
FROM ligne l
JOIN bloc b ON b.id = l.bloc_id
JOIN page p ON p.id = b.page_id
WHERE b.zone = 'corps';
```

**Comment le numéro est calculé.** Les lignes du corps d'une page sont rangées dans l'ordre de lecture : d'abord par l'ordre de leur bloc, puis par leur rang dans le bloc. On les numérote ensuite 1, 2, 3…

**À savoir.**

- Seules les lignes du **corps** sont numérotées : l'en-tête et le pied de page (« Conditions générales – page 7 ») ne comptent pas, comme dans une citation faite à la main. Leurs lignes restent dans la table `ligne`, mais n'apparaissent pas dans la vue.
- Le numéro compte les lignes **enregistrées** : les lignes vides n'en ont pas. Il peut donc différer d'un comptage à l'œil sur le PDF.
- Il dépend de la lecture : deux lectures d'une même page peuvent numéroter différemment. Une citation garde donc `ligne_id`, et le numéro ne sert qu'à l'affichage.
- Si on veut la numérotation de la lecture active seulement, on joint la vue `lecture_retenue`.

### Table `segment`

**Rôle.** Un morceau d'une ligne qui partage la même mise en forme : même police, même taille, même graisse, même couleur. **Table facultative** : une lecture peut ne pas en produire (voir `lecture.avec_segments`). La couche métier pourra s'en servir comme indice (un titre est souvent en gras et plus grand), jamais comme seule preuve.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `ligne_id` | `bigint` | `1` | La ligne découpée. |
| `debut` | `integer` | `0` | Position du premier caractère du morceau dans `ligne.texte`, à partir de 0. |
| `fin` | `integer` | `9` | Position juste après le dernier caractère (non comprise). |
| `police` | `text` | `Arial-BoldMT` | Nom de la police, tel que déclaré dans le PDF. |
| `taille` | `double precision` | `9.5` | Taille de la police, en points. |
| `gras` | `boolean` | `true` | Le morceau est en gras. |
| `italique` | `boolean` | `false` | Le morceau est en italique. |
| `couleur` | `char(7)` | `#1F3864` | Couleur du texte, au format `#RRGGBB` ; vide si l'outil ne la donne pas. |

Dans l'exemple, le segment `debut = 0`, `fin = 9` sur la ligne « Sont exclus les dommages résul- » désigne « Sont excl ».

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `ligne_id` : obligatoire, clé étrangère vers `ligne(id)`, `ON DELETE CASCADE`.
- `debut` : obligatoire, positif ou nul ; `fin` : obligatoire, `fin > debut`.
- **Unique : (`ligne_id`, `debut`)**.
- `police` : obligatoire, avec au moins un caractère visible.
- `taille` : obligatoire, strictement positive.
- `gras`, `italique` : obligatoires.
- `couleur` : facultative (`NULL` si l'outil ne la donne pas) ; si elle est remplie, `CHECK (couleur ~ '^#[0-9A-F]{6}$')` (majuscules).
- **Contrôlé par le code d'insertion** :
  - `fin` ne dépasse pas la longueur de `ligne.texte` ;
  - les segments d'une ligne ne se chevauchent pas ;
  - dès qu'une ligne a des segments, ils la couvrent en entier, de 0 à la longueur de `ligne.texte`, sans trou ;
  - une ligne n'a des segments que si sa lecture a `avec_segments` vrai et que son bloc est `natif` ; dans ce cas, chaque ligne d'un bloc `natif` en a. Symétrique : seules les lignes d'un bloc `reconnu` ont des marques (table `marque`) ; une ligne d'un bloc `invisible` n'a ni segment ni marque.

**Raison des choix.**

- **Des positions plutôt que le texte recopié** : le texte n'existe qu'à un endroit, `ligne.texte`. Un segment ne peut donc pas contredire sa ligne.
- **Positions en caractères, début compris, fin non comprise** (comme en Python : `texte[debut:fin]`). La longueur d'un segment vaut `fin - debut`. Attention : en SQL, `substr` compte à partir de 1, et le morceau s'écrit `substr(texte, debut + 1, fin - debut)`.
- **Couverture complète** : chaque caractère d'une ligne découpée a une mise en forme connue. Un trou voudrait dire qu'un morceau de la ligne a été perdu.
- **Seulement pour le texte natif** : la police, la taille et la couleur sont lues dans le PDF. Un texte reconnu sur une image n'en a pas ; un texte invisible a la police d'un logiciel de reconnaissance, qui ne dit rien de la mise en page.
- **Table facultative** : la mise en forme est un indice utile, mais tous les outils ne la donnent pas. Une lecture sans segments reste complète pour la citation.
- **`gras` et `italique` gardés** : c'est une information fournie par la lecture. Quand l'outil la déduit (du nom de la police, par exemple), la règle est notée dans `lecture.methode`.
- **Couleur facultative, en `#RRGGBB`** : un format unique et lisible, quel que soit le système de couleurs du PDF. Tous les outils ne la donnent pas ; la conversion (depuis le gris, le RVB ou le CMJN) est un choix, noté dans `lecture.methode`.

### Table `marque`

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
- **`source_texte` dit d'où vient l'indice** (segment ou marque), pas d'où vient le texte de la ligne (erreur n° 48). Seule une ligne d'un bloc reconnu porte des marques, et seule une ligne d'un bloc natif porte des segments : la base ne le vérifie pas, c'est au code d'insertion de le garantir.

### Table `cellule`

**Rôle.** Une case d'un tableau, à l'intérieur d'un bloc de type `tableau`. C'est là que se lisent les plafonds, franchises et montants. Une case peut couvrir plusieurs rangées ou colonnes (cases fusionnées). Dans un tableau, la cellule est l'unité qu'on cite, comme la ligne dans le texte.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `bloc_id` | `bigint` | `27` | Le bloc `tableau` qui contient la case. |
| `lecture_id` | `bigint` | `1` | La lecture de la case : celle de son bloc. |
| `rangee` | `integer` | `3` | Rangée de la case dans la grille, à partir de 1. |
| `colonne` | `integer` | `2` | Colonne de la case dans la grille, à partir de 1. |
| `fusion_rangees` | `integer` | `1` | Nombre de rangées couvertes. |
| `fusion_colonnes` | `integer` | `2` | Nombre de colonnes couvertes. |
| `entete` | `boolean` | `false` | La case est une case d'en-tête. |
| `texte` | `text` | `3 000 €\npar sinistre` | Le texte brut de la case, avec ses retours à la ligne ; vide pour une case vide. |
| `x0`, `y0` | `double precision` | `310.2`, `402.0` | Coin haut gauche, en points, sur la page affichée. |
| `x1`, `y1` | `double precision` | `538.6`, `430.5` | Coin bas droit, en points, sur la page affichée. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `bloc_id` : obligatoire, clé étrangère vers `bloc(id)`, `ON DELETE CASCADE`, composée avec `lecture_id` (`cellule_bloc_id_meme_lecture`, « Une lecture ne vise qu'elle-même (migration 013) »).
- `lecture_id` : obligatoire ; écrite par le code d'insertion, toujours celle du bloc.
- **Ajoutée par la migration 013** : `lecture_id`.
- **Unique : (`id`, `lecture_id`)** (migration 013) : visée par la clé composée des contrôles.
- `rangee`, `colonne` : obligatoires, au moins 1.
- **Unique : (`bloc_id`, `rangee`, `colonne`)**.
- `fusion_rangees`, `fusion_colonnes` : obligatoires, `1` par défaut, au moins 1.
- `entete` : obligatoire, `false` par défaut.
- `texte` : obligatoire ; **le texte vide est permis** (case vide).
- `x0`, `y0`, `x1`, `y1` : obligatoires, positifs ou nuls, `x0 <= x1` et `y0 <= y1`.
- **Contrôlé par le code d'insertion** :
  - seul un bloc de type `tableau` a des cellules ;
  - une case fusionnée est enregistrée une seule fois, à sa position en haut à gauche ; les positions qu'elle couvre n'ont pas d'enregistrement ;
  - **la grille n'a pas de trou** : chaque position (rangée, colonne) est occupée par exactement une case, la sienne ou une case fusionnée qui la couvre ;
  - la case tient dans le rectangle de son bloc.

**Raison des choix.**

- **Une grille (rangée, colonne)** : la valeur d'une case n'a de sens qu'avec ses en-têtes de rangée et de colonne (« 3 000 € » sous « Plafond », en face de « Vol »). La position permet de les retrouver.
- **Les cases vides enregistrées** : dans un tableau de garanties, une case vide a souvent un sens (« non garanti », « sans franchise »). L'enregistrer, avec un texte vide, la distingue d'une case oubliée par la lecture, et garde la grille sans trou.
- **Les fusions comptées, pas recopiées** : une case qui couvre deux colonnes n'existe qu'une fois. Recopier son texte dans chaque position laisserait croire à deux valeurs.
- **`entete` déduit, règle notée** : la plupart des outils ne disent pas qu'une case est un en-tête ; on le déduit (première rangée, gras…). La règle est notée dans `lecture.methode`.
- **Le texte brut avec ses retours à la ligne** : une case est citée entière. Les retours à la ligne gardent la forme imprimée ; la lecture du montant se fait dans la couche métier.

### Table `section`

**Rôle.** Une entrée du plan du document (chapitre, article, alinéa…), reconstruit à partir d'une source : signets, sommaire, numérotation… Le plan appartient à une lecture : deux lectures peuvent reconnaître deux plans différents. La section décrit la **forme** du plan (« 2.4-c est sous 2.4 »), pas son sens : savoir que l'article 2.4 est une exclusion relève de la couche métier.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `14` | Clé numérique. |
| `lecture_id` | `bigint` | `1` | La lecture qui a reconnu ce plan. |
| `parent_id` | `bigint` | `9` | La section qui contient celle-ci ; vide au premier niveau. |
| `rang` | `integer` | `3` | Rang parmi les sections de même parent, à partir de 1. |
| `numero` | `text` | `2.4-c` | Le numéro tel qu'imprimé (`2.4-c`, `§37`, `S12`…) ; vide s'il n'y en a pas. |
| `titre` | `text` | `Dommages causés par le gel` | Le titre tel qu'imprimé. |
| `page_id` | `bigint` | `12` | La page où la source situe le titre. |
| `y` | `double precision` | `402.0` | La hauteur du **haut** du titre sur cette page, en points, sur la page affichée. |
| `ligne_titre_id` | `bigint` | `231` | La première ligne du titre, si on a pu la retrouver. |
| `origine` | `text` | `numerotation` | La source principale de la section. |

**Valeurs de `origine`.**

| Valeur | La section a été reconnue par… |
|---|---|
| `signets` | les signets du PDF (le plan cliquable affiché par la visionneuse) |
| `balises` | les balises de structure d'un PDF balisé (titres `H1`, `H2`…) |
| `sommaire` | le sommaire imprimé dans le document |
| `numerotation` | la forme du numéro (`2.4`, puis `2.4-c`…) |
| `typographie` | la mise en forme du texte (taille, gras), lue dans les segments |
| `mise_en_page` | la position sur la page (retrait, espacement, ligne isolée) |
| `modele` | un modèle d'analyse de mise en page |
| `llm` | un grand modèle de langage |
| `manuel` | une personne |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `lecture_id` : obligatoire, clé étrangère vers `lecture(id)`, `ON DELETE CASCADE`.
- `parent_id` : facultatif, clé étrangère vers `section(id)`, `ON DELETE CASCADE`, composée avec `lecture_id` (`section_parent_id_meme_lecture`, migration 013) ; `CHECK (parent_id <> id)`.
- `rang` : obligatoire, au moins 1.
- **Unique : (`lecture_id`, `parent_id`, `rang`), avec `NULLS NOT DISTINCT`**. Sans cette option, PostgreSQL laisserait deux sections de premier niveau prendre le même rang, parce que deux `parent_id` vides ne sont pas considérés comme égaux.
- `numero` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `titre` : obligatoire, avec au moins un caractère visible.
- `page_id` : obligatoire, clé étrangère vers `page(id)`, composée avec `lecture_id` (`section_page_id_meme_lecture`, « Une lecture ne vise qu'elle-même (migration 013) »).
- `y` : obligatoire, positif ou nul.
- `ligne_titre_id` : facultatif, clé étrangère vers `ligne(id)`, composée avec `page_id` (`section_ligne_titre_id_meme_page`) : la ligne du titre est sur la page de la section, donc dans sa lecture.
- **Unique : (`id`, `lecture_id`)** (migration 013) : visée par les clés composées du parent, des entrées du sommaire, des renvois, des contrôles et des rattachements.
- `origine` : obligatoire, `CHECK (origine IN ('signets', 'balises', 'sommaire', 'numerotation', 'typographie', 'mise_en_page', 'modele', 'llm', 'manuel'))`.
- **Contrôlé par le code d'insertion** :
  - `y` ne dépasse pas la hauteur de la page ;
  - le plan n'a pas de boucle (une section n'est jamais sa propre ancêtre) ;
  - les rangs de même parent se suivent sans trou, dans l'ordre (page, `y`) des titres.

Pour `page_id` et `ligne_titre_id`, aucune option de suppression (`NO ACTION`) : on ne peut pas supprimer une page ou une ligne qui situe un titre, sauf en supprimant toute la lecture d'un coup.

**Raison des choix.**

- **Un arbre par `parent_id`** : un contrat a un plan à profondeur variable. Un lien vers le parent décrit toutes les profondeurs sans colonne par niveau.
- **Le numéro en texte, tel qu'imprimé** : `2.4-c`, `§37`, `S12` ne sont pas des nombres, et chaque assureur a ses habitudes. Le garder tel quel permet de citer exactement ; le comprendre est le travail de la reconnaissance, dont le résultat est `parent_id`.
- **`page_id` et `y` toujours remplis, la ligne seulement si on la retrouve** : toutes les sources ne donnent pas une ligne. Un signet donne une page et une hauteur, un sommaire un numéro de page. Le couple (page, `y`) situe toujours la section, et suffit à ordonner le plan et à calculer les fins. La ligne, quand on la retrouve, permet en plus de citer le titre mot pour mot.
- **Ni niveau ni fin stockés** : ils se calculent (vue `table_des_matieres`). Les stocker créerait des valeurs qui pourraient contredire l'arbre.
- **`origine` : la source principale** : plusieurs indices concourent souvent (numéro et gras), mais on note celui qui a été décisif. Cela permet de mesurer la fiabilité de chaque source, et de relire en priorité les sections reconnues par `llm` ou `modele`.

### Table `entree_sommaire`

**Rôle.** Une entrée du sommaire imprimé dans le document, telle qu'on la lit. Le sommaire est ce que **l'auteur du document annonce** : il sert à contrôler le plan reconstruit (une section annoncée mais introuvable, ou trouvée à une autre page, signale une erreur de lecture ou de reconnaissance).

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `lecture_id` | `bigint` | `1` | La lecture qui a lu ce sommaire. |
| `rang` | `integer` | `7` | Rang de l'entrée dans le sommaire, à partir de 1. |
| `numero` | `text` | `2.4` | Le numéro tel qu'imprimé ; vide s'il n'y en a pas. |
| `titre` | `text` | `Les exclusions communes` | Le titre tel qu'imprimé, sans les points de conduite (`.......`). |
| `page_annoncee` | `text` | `12` | Le numéro de page imprimé, tel quel ; vide si l'entrée n'en a pas. |
| `ligne_id` | `bigint` | `48` | La ligne du sommaire où figure l'entrée (la première, si l'entrée tient sur plusieurs lignes). |
| `section_id` | `bigint` | `14` | La section correspondante, si on l'a retrouvée. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `lecture_id` : obligatoire, clé étrangère vers `lecture(id)`, `ON DELETE CASCADE`.
- `rang` : obligatoire, au moins 1 ; **unique : (`lecture_id`, `rang`)**.
- **Unique : (`id`, `lecture_id`)** (migration 013) : visée par les clés composées des contrôles et des rattachements.
- `numero` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `titre` : obligatoire, avec au moins un caractère visible.
- `page_annoncee` : facultative ; si elle est remplie, avec au moins un caractère visible.
- `ligne_id` : obligatoire, clé étrangère vers `ligne(id)`, composée avec `lecture_id` (`entree_sommaire_ligne_id_meme_lecture`, « Une lecture ne vise qu'elle-même (migration 013) »).
- `section_id` : facultatif, clé étrangère vers `section(id)` (sans option de suppression depuis la migration 009, qui a retiré `ON DELETE SET NULL`), composée avec `lecture_id` depuis la migration 013 (`entree_sommaire_section_id_meme_lecture`) ; **unique quand il est rempli** (une contrainte `UNIQUE` ordinaire, qui laisse passer plusieurs valeurs vides, vérifiée tout de suite). La clé étrangère, elle, est vérifiée en fin de transaction (`DEFERRABLE INITIALLY DEFERRED`) : quand une lecture est supprimée, ses sections partent au premier niveau de la cascade, ses renvois au quatrième (lecture → page → bloc → ligne → renvoi) ; vérifiée tout de suite, la clé refuserait la suppression de la lecture entière.
- **Refusé par la base** (décision 31, migration 009) : toute modification. `section_id` est le rattachement d'origine, trouvé par la lecture ; une correction s'ajoute dans `rattachement`, et la vue `rattachement_retenu` donne celui qui fait foi.
- **Contrôlé par le code d'insertion** :
  - les rangs se suivent sans trou, dans l'ordre des lignes.

**Raison des choix.**

- **Le sommaire gardé à part du plan** : le plan est reconstruit, le sommaire est annoncé. Les garder séparés permet de les comparer. Les fondre en une seule table effacerait les désaccords qu'on cherche justement à voir.
- **`page_annoncee` en texte, tel quel** : le numéro imprimé peut différer du numéro réel de la page dans le fichier (couverture non numérotée, pages en chiffres romains, « A-3 »). Le comparer à la page réelle est un contrôle, pas une correction. Elle est facultative, car certaines entrées (un titre de partie, par exemple) n'ont pas de numéro de page.
- **Sans les points de conduite** : ils ne font pas partie du titre, et gêneraient la comparaison avec `section.titre`. Le texte exact, points compris, reste dans `ligne.texte`.
- **Une entrée au plus par section** : sinon la vue `table_des_matieres` afficherait une section deux fois.
- **Le niveau n'est pas stocké** : il se déduit du numéro (`2.4` est sous `2`) ou de la position (le retrait de la ligne, `ligne.x0`).
- ~~**`ON DELETE SET NULL` sur `section_id`** : si on reconstruit le plan, l'entrée du sommaire reste, simplement non rattachée. Le sommaire ne dépend pas du plan.~~ **Remplacé par la migration 009** : on ne reconstruit plus un plan en place (décision 31), une section ne disparaît qu'avec toute sa lecture, et l'entrée avec elle. `SET NULL` aurait modifié l'entrée sans passer par le journal.

### Table `renvoi`

**Rôle.** Un endroit du texte qui renvoie explicitement ailleurs, en nommant sa cible : « voir article 4 », « annexe 1 », « article L113-1 du Code des assurances ». Les renvois de sens (« tel que défini ci-dessus », « les biens mentionnés plus haut ») n'en font pas partie : les comprendre demande une interprétation, qui relève de la couche métier.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `ligne_id` | `bigint` | `231` | La ligne où commence le renvoi. |
| `lecture_id` | `bigint` | `1` | La lecture du renvoi : celle de sa ligne. |
| `debut` | `integer` | `32` | Position du début de la cible dans `ligne.texte`, à partir de 0. |
| `fin` | `integer` | `41` | Position juste après la fin de la cible (non comprise), sur cette ligne. |
| `cible_texte` | `text` | `article 4` | La cible telle qu'écrite, en entier. |
| `type_cible` | `text` | `section` | `section`, `annexe`, `tableau`, `page` ou `externe`. |
| `section_cible_id` | `bigint` | `18` | La section visée, si on l'a retrouvée. |
| `origine` | `text` | `numerotation` | Comment le renvoi a été reconnu. |

Dans l'exemple, sur la ligne « dans les conditions prévues à l'article 4 », `debut = 32` et `fin = 41` désignent « article 4 » : seule la cible est repérée, pas les mots qui l'annoncent (« voir », « prévues à »).

**Valeurs de `origine`.**

| Valeur | Le renvoi a été reconnu par… |
|---|---|
| `lien_pdf` | un lien interne du PDF (zone cliquable qui mène à une autre page) |
| `numerotation` | la forme du texte (« article » suivi d'un numéro, « annexe » suivie d'un numéro…) |
| `llm` | un grand modèle de langage |
| `manuel` | une personne |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `ligne_id` : obligatoire, clé étrangère vers `ligne(id)`, `ON DELETE CASCADE`, composée avec `lecture_id` (`renvoi_ligne_id_meme_lecture`, « Une lecture ne vise qu'elle-même (migration 013) »).
- `lecture_id` : obligatoire ; écrite par le code d'insertion, toujours celle de la ligne.
- **Ajoutée par la migration 013** : `lecture_id`.
- **Unique : (`id`, `lecture_id`)** (migration 013) : visée par les clés composées des contrôles et des rattachements.
- `debut` : obligatoire, positif ou nul ; `fin` : obligatoire, `fin > debut`.
- **Unique : (`ligne_id`, `debut`)**.
- `cible_texte` : obligatoire, avec au moins un caractère visible.
- `type_cible` : obligatoire, `CHECK (type_cible IN ('section', 'annexe', 'tableau', 'page', 'externe'))`.
- `section_cible_id` : facultatif, clé étrangère vers `section(id)` (sans option de suppression depuis la migration 009, qui a retiré `ON DELETE SET NULL`), composée avec `lecture_id` depuis la migration 013 (`renvoi_section_cible_id_meme_lecture`). Vérifiée en fin de transaction (`DEFERRABLE INITIALLY DEFERRED`) : quand une lecture est supprimée, ses sections partent au premier niveau de la cascade, ses renvois au quatrième (lecture → page → bloc → ligne → renvoi) ; vérifiée tout de suite, la clé refuserait la suppression de la lecture entière.
- **Refusé par la base** (décision 31, migration 009) : toute modification. `section_cible_id` est le rattachement d'origine, trouvé par la lecture ; une correction s'ajoute dans `rattachement`, et la vue `rattachement_retenu` donne celui qui fait foi.
- **Seuls les renvois vers une section ou une annexe peuvent viser une section du document** : `CHECK (section_cible_id IS NULL OR type_cible IN ('section', 'annexe'))`.
- `origine` : obligatoire, `CHECK (origine IN ('lien_pdf', 'numerotation', 'llm', 'manuel'))`.
- **Contrôlé par le code d'insertion** :
  - `fin` ne dépasse pas la longueur de `ligne.texte` ;
  - pour un renvoi sur une seule ligne, `texte[debut:fin]` vaut exactement `cible_texte` ;
  - pour un renvoi sur deux lignes, `fin` est la fin de la première ligne, et `cible_texte` garde la cible entière.

**Raison des choix.**

- **Ancré sur une ligne, par position** : comme les segments, le renvoi ne recopie pas le texte de la ligne. On le retrouve à l'endroit exact où il est imprimé, et on peut le citer. Un renvoi sur deux lignes (« l'ar- / ticle 4 ») est ancré sur la première.
- **La cible seule, pas l'expression** : « voir », « prévues à », « conformément à » varient sans changer la cible. Repérer la cible seule permet de vérifier, sur une ligne, que la position et `cible_texte` disent la même chose.
- **`cible_texte` gardée telle qu'écrite** : même quand on retrouve la section visée, le texte d'origine reste. On peut toujours vérifier que le rattachement est juste.
- **`type_cible`** : distingue ce qu'on peut chercher dans ce PDF (section, annexe, tableau, page) de ce qui est ailleurs (`externe`). Les renvois externes, au Code des assurances ou aux conditions particulières, gardent seulement leur texte : leur cible n'est pas dans ce document.
- **Une annexe peut viser une section** : une annexe figure souvent dans le plan comme une section. Les cibles `tableau` et `page` ne sont pas rattachées pour l'instant (voir « Questions ouvertes »).
- **Seulement les renvois explicites** : un renvoi qui nomme sa cible se reconnaît sans interpréter. « Tel que défini ci-dessus » demande de comprendre le texte : c'est le travail de la couche métier.
- ~~**`ON DELETE SET NULL` sur `section_cible_id`** : si on reconstruit le plan, le renvoi reste, simplement non rattaché.~~ **Remplacé par la migration 009**, pour la même raison que `entree_sommaire.section_id`.
- **Un rattachement douteux** (le renvoi de A 5.4 vers « 2.4 ») est signalé par un contrôle (`controle_document`) ; s'il est faux, on ajoute une correction, avec sa raison, sans relire tout le document (table `rattachement`) ; le rattachement d'origine reste.
- **`origine`** : un lien du PDF est posé par l'auteur, un `llm` interprète. Comme pour les sections, on peut relire en priorité les renvois les moins sûrs.

### Vue `table_des_matieres`

**Rôle.** Le plan de chaque document, prêt à lire : une ligne par section de la **lecture retenue** de chaque document (vue `lecture_retenue`), avec son niveau, son chemin dans le plan, ses pages de début et de fin, et la page annoncée par le sommaire.

```sql
CREATE VIEW table_des_matieres AS
WITH RECURSIVE arbre AS (
    SELECT s.id, 1 AS niveau, ARRAY[s.numero] AS numeros, ARRAY[s.titre] AS titres
    FROM section s
    WHERE s.parent_id IS NULL
    UNION ALL
    SELECT s.id, a.niveau + 1, a.numeros || s.numero, a.titres || s.titre
    FROM section s
    JOIN arbre a ON s.parent_id = a.id
),
ordonne AS (
    SELECT s.id, s.lecture_id, a.niveau, p.numero AS page_debut, s.y AS y_debut,
           row_number() OVER (PARTITION BY s.lecture_id ORDER BY p.numero, s.y, a.niveau) AS ordre
    FROM section s
    JOIN arbre a ON a.id = s.id
    JOIN page p ON p.id = s.page_id
)
SELECT d.id          AS document_id,
       d.empreinte,
       l.id          AS lecture_id,
       s.id          AS section_id,
       o.ordre,
       o.niveau,
       s.numero,
       s.titre,
       s.parent_id,
       array_to_string(a.numeros, ' › ') AS chemin_numeros,
       array_to_string(a.titres, ' › ')  AS chemin_titres,
       o.page_debut,
       o.y_debut,
       coalesce((SELECT min(n.page_debut)
                 FROM ordonne n
                 WHERE n.lecture_id = o.lecture_id AND n.ordre > o.ordre AND n.niveau <= o.niveau),
                l.nb_pages_lues) AS page_fin,
       s.ligne_titre_id AS ligne_debut_id,
       s.origine,
       e.page_annoncee
FROM section s
JOIN lecture_retenue r ON r.lecture_id = s.lecture_id
JOIN lecture  l ON l.id = s.lecture_id
JOIN document d ON d.id = l.document_id
JOIN arbre    a ON a.id = s.id
JOIN ordonne  o ON o.id = s.id
LEFT JOIN rattachement_retenu rr ON rr.sorte = 'entree_sommaire' AND rr.section_id = s.id
LEFT JOIN entree_sommaire e ON e.id = rr.element_id;
```

**Recréée par la migration 009** : la vue est recréée avec `JOIN lecture_retenue r ON r.lecture_id = s.lecture_id` à la place de `JOIN lecture l ON l.id = s.lecture_id AND l.active` (version de la migration 004) (la lecture reste jointe pour `nb_pages_lues`), et la page annoncée vient du rattachement qui fait foi (vue `rattachement_retenu`) plutôt que de `entree_sommaire.section_id`. Elle montre alors le plan de la lecture retenue de chaque document.

**Comment les colonnes calculées sont obtenues.**

- **`niveau`** : 1 pour une section sans parent, puis le niveau du parent plus un, en descendant l'arbre.
- **`chemin_numeros`, `chemin_titres`** : les numéros (ou titres) des ancêtres puis de la section, séparés par « › » (« 2 › 2.4 › 2.4-c »). Une section sans numéro est sautée dans `chemin_numeros`, parce que `array_to_string` ignore les valeurs vides.
- **`ordre`** : la place de la section dans le document, en lisant les titres de page en page, de haut en bas. Si deux titres sont à la même hauteur, le parent passe avant l'enfant.
- **`page_fin`** : la page où commence la section suivante **de même niveau ou de niveau supérieur**. Les sous-sections font donc partie de leur section : l'article 2.4 s'étend sur 2.4-a, 2.4-b, 2.4-c. Pour la dernière section, c'est la dernière page lue.
- **`page_annoncee`** : vient de l'entrée du sommaire rattachée à la section, s'il y en a une, selon le rattachement qui fait foi (vue `rattachement_retenu`).

**À savoir.** `page_fin` est la page où **commence** la section suivante, sans correction. Si celle-ci commence tout en haut d'une page, la section courante a en fait fini à la page d'avant. La vue ne le corrige pas : il faudrait un seuil arbitraire (« moins de 10 % de la hauteur »), et elle ne lit pas les lignes. C'est un choix de simplicité.

### Une lecture ne change plus (migration 009)

**Rôle.** Une lecture est la trace de ce qu'un outil et une version des règles ont produit. Pour qu'on puisse toujours comparer deux versions, rien de ce qu'elle a produit ne change après son enregistrement : une nouvelle règle, ou un nouvel aiguillage, donne une nouvelle lecture (décision 31). Ce n'est plus seulement une habitude du code : **la base le refuse**, par des déclencheurs (triggers).

| Table | Ajout (`INSERT`) | Modification (`UPDATE`) | Suppression d'une ligne (`DELETE`) |
|---|---|---|---|
| `lecture` | permis | refusée | refusée si la lecture est inscrite au journal `activation` (par sa clé étrangère) |
| `page`, `bloc`, `ligne`, `segment`, `marque`, `cellule`, `section`, `entree_sommaire`, `renvoi` | **permis seulement dans la transaction qui a créé leur lecture** (migration 010) | refusée | permise seulement en cascade, quand la lecture entière est supprimée |
| `controle_document`, `rattachement` | permis (on y ajoute par principe) | refusée | idem |
| `activation`, `relecture` | permis | refusée | refusée |
| `reponse_outil` (migration 010) | permis | refusée | refusée |
| `document` (migration 010) | permis | refusée | permise seulement si aucune lecture, aucune réponse ni aucune inscription au journal `activation` ne s'y rattache (clés étrangères `RESTRICT`) |

`TRUNCATE` (vider une table d'un coup, sans passer par les lignes) est refusé sur toutes ces tables, `document` et `reponse_outil` compris : sinon il contournerait les déclencheurs de ligne.

**Messages de refus de `document` et `reponse_outil`** (migration 010) : ils citent la décision 38, pas la 31, qui parle des lectures. « modification refusée sur « document » : ne change plus (SCHEMA.md, décision 38) » ; « suppression refusée sur « reponse_outil » : ne change plus (SCHEMA.md, décision 38) » ; « TRUNCATE refusé sur « document » (SCHEMA.md, décision 38) ». La suppression d'un document qui a une lecture ou une réponse est refusée par sa clé étrangère, avec le message ordinaire de PostgreSQL. De même, un `TRUNCATE` simple de `document` ou de `reponse_outil` est déjà refusé par PostgreSQL lui-même, parce que d'autres tables y renvoient (« cannot truncate a table referenced in a foreign key constraint ») ; seul `TRUNCATE … CASCADE` atteint le déclencheur et son message. La base refuse dans les deux cas.

**Comment la base refuse un ajout à une lecture enregistrée** (migration 010, décision 38). Tout ce qu'une lecture produit est écrit dans la transaction qui la crée (`enregistrer`, une seule transaction). Avant chaque ajout dans une table produite par une lecture, un déclencheur retrouve la lecture en remontant les parents (tableau ci-dessous) et refuse l'ajout si `lecture.transaction` ne vaut pas `pg_current_xact_id()`. Message : « ajout refusé sur « bloc » : une lecture enregistrée ne se complète pas (SCHEMA.md, décision 38) ». Coût : une recherche par ligne ajoutée, sur des clés déjà indexées. Une lecture interrompue se refait donc en entier, en nouvelle lecture ; les réponses déjà payées sont réutilisées (table `reponse_outil`).

**Issue de secours** (décision 38). Une valeur fausse dans une table qui ne change plus (`document`, `reponse_outil`, une lecture et ses produits) se corrige par une **migration de correction**, écrite pour ce seul cas. Dans sa propre transaction, elle désactive **seulement le déclencheur qui refuse la modification (`BEFORE UPDATE`) de la seule table corrigée**, jamais les autres, corrige la seule ligne visée en vérifiant l'ancienne valeur (`UPDATE … WHERE id = … AND colonne = <valeur fausse>`), **échoue si la correction ne touche pas exactement une ligne** (tout est alors annulé, le déclencheur compris), puis réactive le déclencheur ; un commentaire dit la valeur fausse, la bonne, la raison et qui a décidé. Elle suit le chemin de toute migration : texte validé par Stéphane, vérification indépendante, application par `--migrer` avec son accord ; elle laisse sa trace dans `migration_appliquee` (empreinte, date) et dans Git. **`lecture.transaction` ne se corrige jamais par cette voie** : c'est le verrou lui-même, il ne doit pas pouvoir s'ouvrir. Une correction qui échoue n'est pas inscrite au suivi : elle n'a jamais été appliquée, puisque tout a été annulé ; on corrige son fichier sous le même numéro, ce qui ne contredit pas la règle « une migration appliquée ne se modifie jamais ». Si les corrections deviennent fréquentes, un journal `correction_document` (sur le modèle de `rattachement`) remplacera cette procédure. Les tests de la migration 010 vérifient la procédure : une correction réussit ; juste après, le déclencheur refuse de nouveau toute modification ; une correction dont l'ancienne valeur ne correspond pas fait échouer la migration, sans rien changer.

**Comment la base reconnaît une suppression en cascade.** Quand une lecture est supprimée, PostgreSQL supprime d'abord la lecture, puis ses pages, puis leurs blocs, et ainsi de suite. Au moment où une ligne d'une table est supprimée en cascade, son parent n'existe déjà plus. La règle est donc : **une ligne ne peut être supprimée que si son parent a déjà disparu**. Le parent de chaque table est celui de sa cascade :

| Table | Parent |
|---|---|
| `page`, `section`, `entree_sommaire`, `controle_document` | `lecture` |
| `bloc` | `page` |
| `ligne`, `cellule` | `bloc` |
| `segment`, `marque`, `renvoi` | `ligne` |
| `rattachement` | `entree_sommaire` ou `renvoi` |

Supprimer seule une ligne de texte, une case ou une section, la lecture restant, est donc refusé. Un test vérifie les deux cas : la suppression d'une lecture jamais active efface tout ; la suppression directe d'une ligne est refusée.

**Comment on corrige un rattachement.** On ne modifie ni l'entrée du sommaire ni le renvoi : on ajoute une correction dans `rattachement`, et la vue `rattachement_retenu` dit ce qui fait foi. Le rattachement d'origine reste lisible dans la lecture.

**Raison des choix.**

- **Dans la base, pas seulement dans le code** : c'est le choix de Stéphane (9 déc. 2026). Le code s'abstenait déjà de modifier une lecture, mais rien ne l'empêchait, et une erreur de programmation ou une commande à la main aurait effacé une trace sans bruit.
- **Une exception à la décision 1**, assumée : on y évitait les déclencheurs, logique cachée dans la base. Ceux-ci sont décrits ici, peu nombreux, et chacun a son test. Ils ne calculent rien et n'écrivent rien : ils refusent.
- **La lecture elle-même ne change plus du tout** : choisir la lecture utilisée ne modifie pas la lecture, c'est une inscription au journal `activation`. 
- **Les rattachements se corrigent par ajout**, comme les activations : corriger un renvoi mal rattaché ne demande pas de relire tout le document, et le rattachement d'origine reste. La règle « rien ne se modifie dans une lecture » n'a ainsi **aucune exception**.
- **Le parent déjà disparu, plutôt qu'un réglage de session** : on aurait pu autoriser la suppression par un réglage (« je supprime une lecture »), mais un réglage peut être posé par erreur. Le parent disparu ne se produit que dans une vraie cascade.

### Une lecture ne vise qu'elle-même (migration 013)

**Règle.** Tout ce qu'une lecture enregistre ne vise que des éléments de la même lecture, et la ligne du titre d'une section est sur la page de la section. Avant la 013, rien dans la base ne l'empêchait (erreur connue n° 12) : une section, une entrée de sommaire, un renvoi, un contrôle ou un rattachement pouvait viser la page, la ligne ou la section d'une autre lecture, et le titre d'une section pouvait être lu sur une autre page que la sienne. Dans les deux cas, la traçabilité jusqu'au texte du contrat était cassée.

**Comment la base la tient (décision 42).** Chaque table qui vise un élément d'une lecture porte elle-même sa lecture (`lecture_id`), et chaque lien est une clé étrangère composée (lien, `lecture_id`) vers (`id`, `lecture_id`) de la cible. Un lien vers une autre lecture ne trouve pas sa cible : il est refusé, à l'ajout comme à la modification, sans dépendre du gel de la 009. Un lien facultatif vide n'est pas vérifié (`MATCH SIMPLE`).

- `lecture_id` est ajouté à `bloc`, `ligne`, `cellule`, `renvoi` et `rattachement`, et `page_id` à `ligne`. Ces colonnes sont obligatoires, **écrites par le code d'insertion** (jamais par un déclencheur), et tenues par une clé composée vers le parent : elles valent toujours celles du parent.
- La ligne du titre d'une section est visée par (`ligne_titre_id`, `page_id`). Même page veut dire même lecture : la page de la section appartient à la lecture de la section, et la page d'une ligne à la lecture de la ligne.
- Unicités ajoutées pour être visées : `UNIQUE (id, lecture_id)` sur `page`, `bloc`, `ligne`, `cellule`, `section`, `entree_sommaire`, `renvoi` ; `UNIQUE (id, page_id, lecture_id)` sur `bloc` ; `UNIQUE (id, page_id)` sur `ligne`.
- Ces clés remplacent les clés simples qu'elles contiennent, avec la même action à la suppression.

| Contrainte | Colonnes | Vise | Cible supprimée | Vérifiée |
|---|---|---|---|---|
| `bloc_page_id_meme_lecture` | (`page_id`, `lecture_id`) | `page` | `CASCADE` | tout de suite |
| `ligne_bloc_id_meme_page` | (`bloc_id`, `page_id`, `lecture_id`) | `bloc` | `CASCADE` | tout de suite |
| `cellule_bloc_id_meme_lecture` | (`bloc_id`, `lecture_id`) | `bloc` | `CASCADE` | tout de suite |
| `renvoi_ligne_id_meme_lecture` | (`ligne_id`, `lecture_id`) | `ligne` | `CASCADE` | tout de suite |
| `section_page_id_meme_lecture` | (`page_id`, `lecture_id`) | `page` | refusée | tout de suite |
| `section_ligne_titre_id_meme_page` | (`ligne_titre_id`, `page_id`) | `ligne` | refusée | tout de suite |
| `section_parent_id_meme_lecture` | (`parent_id`, `lecture_id`) | `section` | `CASCADE` | tout de suite |
| `entree_sommaire_ligne_id_meme_lecture` | (`ligne_id`, `lecture_id`) | `ligne` | refusée | tout de suite |
| `entree_sommaire_section_id_meme_lecture` | (`section_id`, `lecture_id`) | `section` | refusée | fin de transaction |
| `renvoi_section_cible_id_meme_lecture` | (`section_cible_id`, `lecture_id`) | `section` | refusée | fin de transaction |
| `controle_document_<cible>_meme_lecture` (7) | (`<cible>`, `lecture_id`) | `page`, `bloc`, `ligne`, `cellule`, `section`, `entree_sommaire`, `renvoi` | refusée | tout de suite |
| `rattachement_entree_sommaire_id_meme_lecture` | (`entree_sommaire_id`, `lecture_id`) | `entree_sommaire` | `CASCADE` | tout de suite |
| `rattachement_renvoi_id_meme_lecture` | (`renvoi_id`, `lecture_id`) | `renvoi` | `CASCADE` | tout de suite |
| `rattachement_section_id_meme_lecture` | (`section_id`, `lecture_id`) | `section` | refusée | fin de transaction |

« Refusée » veut dire `NO ACTION`. Supprimer une lecture entière marche toujours : tout part dans la même commande. « Fin de transaction » veut dire `DEFERRABLE INITIALLY DEFERRED`, comme dans la 009 : une section peut être visée avant d'être écrite, dans la même transaction.

**Aucune de ces clés ne se contourne par une colonne vide** (critère L15). Dans chaque clé, toute colonne autre que le lien lui-même est obligatoire : `lecture_id` partout, `page_id` de `ligne` et de `section`. Seul le lien peut être vide, quand il est facultatif, et un lien vide ne vise rien. Le `lecture_id` d'un rattachement est toujours tenu, parce qu'un rattachement a exactement un élément (`rattachement_un_element`) et que la clé de cet élément porte la lecture.

**Un refus** est une erreur de clé étrangère de PostgreSQL (code `23503`) qui nomme la contrainte, donc le lien.

**Données déjà présentes.** La 013 vérifie d'abord chaque lien. Si une ligne vise une autre lecture, ou a la ligne de son titre sur une autre page, la 013 s'arrête sans rien changer, en nommant le lien. Exemples de messages : « migration 013 refusée : N ligne(s) de section.page_id visent une autre lecture (SCHEMA.md, erreur n° 12) » ; « … de section.ligne_titre_id ont la ligne du titre sur une autre page … ». Sinon, elle remplit `lecture_id` et `page_id` depuis le parent, les rend obligatoires et pose les clés. Le gel de la 009 est levé pendant ce seul remplissage, puis remis. Tout se fait dans la seule transaction où l'outil de migration applique la 013 : la 013 ne contient aucune commande de transaction. Après la 013, chaque déclencheur `<table>_figee` est de nouveau actif. Le 16 déc. 2026, la vraie base est vide.

### Une réponse ne sert qu'à son appel (migration 014)

**Règle.** Un doublon vise la réponse retenue de son propre appel. Un bloc reconnu vise la réponse retenue de son document, de sa page et de son outil. Avant la 014, la base ne vérifiait que l'existence de la réponse (erreurs n° 41 et 45) : deux réussites payées pouvaient exister pour un même appel, et un bloc pouvait citer comme preuve la réponse d'un autre document.

**Comment la base la tient (décision 43).** Même procédé que la 013 : des clés étrangères composées, pas de déclencheur.

- `reponse_outil.retenue` : `boolean NOT NULL GENERATED ALWAYS AS (erreur IS NULL AND doublon_de IS NULL) STORED`, vrai pour la réponse retenue de son appel.
- `reponse_outil.vise_une_retenue` et `bloc.vise_une_retenue` : `boolean NOT NULL GENERATED ALWAYS AS (true) STORED`. C'est la valeur que les clés comparent à `retenue`. Aucune colonne calculée ne peut être écrite (`428C9`).
- `bloc.document_id` (`bigint`) et `bloc.numero_page` (`integer`) : obligatoires, écrits par le code d'insertion, toujours ceux de la lecture et de la page du bloc.
- Unicités ajoutées pour être visées : `reponse_outil_cle_d_appel` (`id`, `document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil`, `reglages`, `retenue`) ; `reponse_outil_cle_de_page` (`id`, `document_id`, `numero_page`, `outil`, `version_outil`, `retenue`) ; sur `page`, (`id`, `lecture_id`, `numero`). Celle de `lecture` (`id`, `document_id`) existe depuis la 009.
- Index `bloc_lecture_id` sur `bloc (lecture_id)`, selon la règle générale des clés étrangères.

| Contrainte | Colonnes | Vise | Cible supprimée | Remplace |
|---|---|---|---|---|
| `reponse_outil_doublon_de_meme_appel` | (`doublon_de`, `document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil`, `reglages`, `vise_une_retenue`) | `reponse_outil` (`id`, …, `retenue`) | refusée | `reponse_outil_doublon_de_fkey` |
| `bloc_reponse_de_sa_page` | (`reponse_outil_id`, `document_id`, `numero_page`, `outil`, `version_outil`, `vise_une_retenue`) | `reponse_outil` (`id`, …, `retenue`) | refusée | `bloc_reponse_outil_id_fkey` |
| `bloc_document_de_sa_lecture` | (`lecture_id`, `document_id`) | `lecture` (`id`, `document_id`) | refusée, en fin de transaction | — |
| `bloc_numero_de_sa_page` | (`page_id`, `lecture_id`, `numero_page`) | `page` (`id`, `lecture_id`, `numero`) | `CASCADE` | — |

Toutes sont vérifiées tout de suite, sauf `bloc_document_de_sa_lecture`, vérifiée en fin de transaction (ou à `SET CONSTRAINTS ALL IMMEDIATE`). Conséquence, relevée par la vérification n° 15 : un bloc dont le `document_id` est faux, supprimé avec sa lecture dans la même transaction, ne déclenche aucune erreur, puisqu'à la validation il ne reste rien à vérifier ; la base ne garde jamais un bloc faux. Les index `reponse_outil_doublon_de` et `bloc_reponse_outil_id` restent : ils couvrent la première colonne des deux premières clés.

**Aucune de ces clés ne se contourne par une colonne vide** (critère R6). Elles sont en `MATCH SIMPLE`, et toute colonne autre que le lien lui-même est obligatoire. Seuls `doublon_de` et `reponse_outil_id` peuvent être vides : ce n'est alors pas un doublon, ou pas un bloc reconnu (un bloc reconnu a toujours sa réponse, par `bloc_reconnu_a_sa_reponse`). `MATCH FULL` est écarté : il refuserait les lignes ordinaires, dont le lien est vide et le reste rempli.

**Un seul chemin de cascade vers `bloc`** (erreur n° 53, vérification n° 14 ; critères R14 et R14b). Le gel de la 009 (`bloc_en_cascade`) n'accepte la suppression d'un bloc que si sa page a déjà disparu. Une cascade directe lecture → bloc, à côté de lecture → page → bloc, ferait dépendre la suppression d'une lecture de l'ordre où PostgreSQL déclenche les clés : l'ordre des noms, donc des OID, qui s'inverse après une restauration ou quand le compteur d'OID franchit un seuil (99 999 → 100 000). `bloc_document_de_sa_lecture` ne fait donc rien à la suppression ; vérifiée en fin de transaction, elle trouve les blocs déjà partis avec leur page. `NO ACTION` vérifiée tout de suite est écartée : son contrôle passe avant que la page ait emporté les blocs, et refuse toute suppression.

**Les 20 clés de la 013 restent telles quelles.** Les noms nouveaux ne finissent ni par `_meme_lecture` ni par `_meme_page`.

**Même migration, sur `reponse_outil`** : `reponse_outil_reglages_sans_null` remplace le contrôle de la 008, qui laissait passer un `null` dans une liste (erreur n° 44) ; `reponse_outil_reglages_taille` borne les réglages à 1024 octets binaires (erreur n° 51 ; raison dans la table `reponse_outil`). **Les formes de nom** (règle générale) sont posées sur `lecture`, `bloc` et `reponse_outil` (erreur n° 47), à la place des contrôles « au moins un caractère visible ».

**Un refus** est une erreur de PostgreSQL qui nomme la contrainte : `23503` pour une clé, `23514` pour un `CHECK`, `23502` pour une colonne vide.

**Données déjà présentes.** La 014 vérifie d'abord chaque règle. Si une ligne en viole une, elle s'arrête sans rien changer, en nommant la règle et l'erreur. Exemple : « migration 014 refusée : N réponse(s) doublon ne visent pas la retenue de leur appel (SCHEMA.md, erreur n° 45) ». Les règles vérifiées sont : doublon hors de son appel (n° 45) ; bloc reconnu hors de sa page, de son outil ou de la retenue (n° 41) ; `null` dans des réglages (n° 44) ; réglages trop gros (n° 51) ; forme de nom dans `lecture`, `bloc` ou `reponse_outil` (n° 47). Sinon, elle remplit `bloc.document_id` et `bloc.numero_page` depuis le parent (le gel de la 009 est levé pour ce seul remplissage, puis remis), les rend obligatoires et pose le reste. Elle ne contient aucune commande de transaction. D'après le relevé du 16 déc. 2026 (comme `lecteur`), la vraie base est vide ; le relevé fait avant le `--migrer` le confirmera.

### Table `controle_document`

**Rôle.** Un signal émis par un contrôle sur un élément d'une lecture : « ce renvoi vise peut-être la mauvaise section », « l'aiguillage a hésité entre tableau et texte », « deux outils ne lisent pas la même chose dans ce bloc ». Les contrôles de la couche document ne visent que des éléments de la couche document (décision 34) ; ceux de la couche métier auront leur propre table. **Seuls les signaux sont enregistrés** : un contrôle qui passe ne laisse pas de ligne. La liste des contrôles appliqués à une lecture, avec leurs versions, est notée dans `lecture.methode` : un élément sans signal a passé tous ces contrôles.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `lecture_id` | `bigint` | `1` | La lecture contrôlée. |
| `page_id` | `bigint` | | La page visée. |
| `bloc_id` | `bigint` | `27` | Le bloc visé. |
| `ligne_id` | `bigint` | | La ligne visée. |
| `cellule_id` | `bigint` | | La case visée. |
| `section_id` | `bigint` | | La section visée. |
| `entree_sommaire_id` | `bigint` | | L'entrée du sommaire visée. |
| `renvoi_id` | `bigint` | | Le renvoi visé. |
| `regle` | `text` | `aiguillage-hesitant` | Le nom du contrôle ; `manuel` pour un signal posé par une personne. |
| `version_regle` | `text` | `1` | La version du contrôle, telle qu'écrite dans son code (décision 36) ; `manuel` pour un signal posé par une personne. |
| `message` | `text` | `cadre à deux colonnes : tableau ou liste à puces` | Le signal, en clair. |
| `detail` | `jsonb` | `{"retenu": "tableau", "second_choix": "texte", "ecart": 0.04}` | Les valeurs mesurées, les seuils, le second choix ; vide si le contrôle n'a rien à ajouter. |
| `signale_le` | `timestamptz` | `2026-12-10 09:12:00+01` | Date du signal. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `lecture_id` : obligatoire, clé étrangère vers `lecture(id)`, `ON DELETE CASCADE`.
- `page_id` : facultatif, clé étrangère vers `page(id)`.
- `bloc_id` : facultatif, clé étrangère vers `bloc(id)`.
- `ligne_id` : facultatif, clé étrangère vers `ligne(id)`.
- `cellule_id` : facultatif, clé étrangère vers `cellule(id)`.
- `section_id` : facultatif, clé étrangère vers `section(id)`.
- `entree_sommaire_id` : facultatif, clé étrangère vers `entree_sommaire(id)`.
- `renvoi_id` : facultatif, clé étrangère vers `renvoi(id)`.
- Les sept cibles n'ont pas d'option de suppression (`NO ACTION`, comme `section.page_id`). Depuis la migration 013, chacune est composée avec `lecture_id` (`controle_document_<cible>_meme_lecture`, « Une lecture ne vise qu'elle-même (migration 013) ») : la cible appartient à la lecture du contrôle.
- **Exactement une cible** : `CONSTRAINT controle_document_une_cible CHECK (num_nonnulls(page_id, bloc_id, ligne_id, cellule_id, section_id, entree_sommaire_id, renvoi_id) = 1)`.
- `regle`, `version_regle`, `message` : obligatoires, avec au moins un caractère visible.
- `detail` : facultatif ; s'il est rempli, `CHECK (jsonb_typeof(detail) = 'object')`.
- `signale_le` : obligatoire, vaut par défaut l'heure d'insertion.
- **Index** sur `lecture_id` et sur chacune des sept cibles, selon la règle générale des clés étrangères.
- **Refusé par la base** : toute modification ; la suppression hors cascade (voir « Une lecture ne change plus »).
- **Contrôlé par le code d'insertion** : le contrôle (`regle`, `version_regle`) figure dans la liste de `lecture.methode`, sauf `manuel`.

**Raison des choix.**

- **Une colonne par sorte de cible, exactement une remplie** : la base vérifie que la cible existe, ce qu'une paire « type + numéro » ne permettrait pas.
- **`lecture_id` en plus de la cible** : « tous les signaux de cette lecture » se lit sans passer par sept jointures, et la cascade de suppression part de la lecture.
- **La version sur chaque signal, pas seulement dans `methode`** : un contrôle peut être ajouté après la lecture (une nouvelle règle passée sur une ancienne lecture). Chaque signal dit donc lui-même quelle version l'a émis.
- **Seulement les signaux** : enregistrer chaque contrôle réussi donnerait une ligne par ligne de texte et par règle, sans rien apprendre de plus que la liste de `methode`.
- **L'hésitation de l'aiguillage est un signal** (décision 37) : `aiguillage-hesitant`, avec le second choix dans `detail`. C'est le premier signal de doute de l'étape 8, au même endroit que les autres.
- **Les signaux `manuel`** : quand l'expert trouve une erreur qu'aucun contrôle n'a signalée, il pose d'abord un signal `manuel`, puis le relit. Leur nombre mesure les **erreurs silencieuses** : celles que les contrôles automatiques ont laissé passer.
- **`ON DELETE CASCADE` depuis la lecture** : les signaux font partie de ce que la lecture a produit. Une lecture ratée, jamais active, part avec ses signaux. Une lecture dont un signal a été relu reste protégée, par la relecture (`relecture`, `RESTRICT`).

### Table `rattachement`

**Rôle.** Une correction de rattachement : une entrée du sommaire rattachée à une autre section, un renvoi rattaché à une autre cible. Le rattachement d'origine reste figé dans la lecture (`entree_sommaire.section_id`, `renvoi.section_cible_id`) ; les corrections s'ajoutent ici, et **la dernière fait foi** (vue `rattachement_retenu`). C'est le modèle du journal `activation` : on n'y fait qu'ajouter.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique ; donne l'ordre des corrections. |
| `entree_sommaire_id` | `bigint` | | L'entrée du sommaire corrigée. |
| `renvoi_id` | `bigint` | `8` | Le renvoi corrigé. |
| `lecture_id` | `bigint` | `1` | La lecture de l'élément corrigé. |
| `section_id` | `bigint` | `31` | La section retenue désormais ; vide pour retirer le rattachement. |
| `raison` | `text` | `renvoi 2.4 : la cible est 5.4, même chapitre` | Pourquoi. |
| `decide_par` | `text` | `Stéphane` | Qui a décidé. |
| `fait_le` | `timestamptz` | `2026-12-10 09:30:00+01` | Date de la correction. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `entree_sommaire_id` : facultatif, clé étrangère vers `entree_sommaire(id)`, `ON DELETE CASCADE`, composée avec `lecture_id` (`rattachement_entree_sommaire_id_meme_lecture`, « Une lecture ne vise qu'elle-même (migration 013) »).
- `renvoi_id` : facultatif, clé étrangère vers `renvoi(id)`, `ON DELETE CASCADE`, composée avec `lecture_id` (`rattachement_renvoi_id_meme_lecture`).
- **Exactement un élément** : `CHECK (num_nonnulls(entree_sommaire_id, renvoi_id) = 1)`. La lecture du rattachement est donc toujours tenue par l'une des deux clés.
- `lecture_id` : obligatoire ; écrite par le code d'insertion, toujours celle de l'élément corrigé.
- **Ajoutée par la migration 013** : `lecture_id`.
- `section_id` : facultatif, clé étrangère vers `section(id)`, vérifiée en fin de transaction (`DEFERRABLE INITIALLY DEFERRED`), comme `renvoi.section_cible_id` ; composée avec `lecture_id` depuis la migration 013 (`rattachement_section_id_meme_lecture`).
- `raison`, `decide_par` : obligatoires, avec au moins un caractère visible.
- `fait_le` : obligatoire, vaut par défaut l'heure d'insertion.
- **Index** sur chacune des trois clés étrangères.
- **Refusé par la base** : toute modification ; la suppression hors cascade.
- **Contrôlé par le code d'insertion** :
  - pour un renvoi, la section n'est remplie que si `type_cible` est `section` ou `annexe` (comme `renvoi.section_cible_id`) ;
  - une section reste annoncée par une entrée du sommaire au plus, une fois les corrections appliquées : l'unicité de `entree_sommaire.section_id` ne peut plus être vérifiée par la base sur le rattachement retenu.

### Vue `rattachement_retenu`

**Rôle.** Le rattachement qui fait foi pour chaque entrée du sommaire et chaque renvoi : la dernière correction s'il y en a une, sinon celui d'origine.

```sql
CREATE VIEW rattachement_retenu AS
SELECT 'entree_sommaire' AS sorte, e.id AS element_id,
       coalesce(c.section_id, CASE WHEN c.id IS NULL THEN e.section_id END) AS section_id,
       c.id IS NOT NULL AS corrige
FROM entree_sommaire e
LEFT JOIN LATERAL (SELECT r.id, r.section_id FROM rattachement r
                   WHERE r.entree_sommaire_id = e.id ORDER BY r.id DESC LIMIT 1) c ON true
UNION ALL
SELECT 'renvoi', v.id,
       coalesce(c.section_id, CASE WHEN c.id IS NULL THEN v.section_cible_id END),
       c.id IS NOT NULL
FROM renvoi v
LEFT JOIN LATERAL (SELECT r.id, r.section_id FROM rattachement r
                   WHERE r.renvoi_id = v.id ORDER BY r.id DESC LIMIT 1) c ON true;
```

**À savoir.** Une correction qui retire le rattachement (`section_id` vide) l'emporte sur celui d'origine : `section_id` est alors vide, et `corrige` vrai.

**Raison des choix.**

- **Une seule source pour chaque chose** : la lecture dit ce que la lecture a trouvé, les corrections disent ce qu'on a corrigé, et la vue dit ce qui fait foi. Aucune colonne n'est modifiée, donc rien ne peut changer sans laisser de trace : la règle « une lecture ne change plus » n'a aucune exception (décision 31).
- **Pas d'ancienne section dans la correction** : elle se déduit (la correction d'avant, ou le rattachement d'origine). La recopier ferait une seconde source.
- **Le prix** : l'unicité « une entrée du sommaire au plus par section » ne vaut plus, dans la base, que pour le rattachement d'origine ; sur le rattachement retenu, elle est vérifiée par le code.
- **Dans la couche document** : il ne parle que de sections, d'entrées et de renvois. Si la correction vient d'une relecture, c'est la raison qui le dit, pas un lien vers la relecture : la couche document ne pointe jamais plus haut.

### Table `activation`

**Rôle.** Le journal des choix de lecture : chaque inscription dit quelle lecture d'un document la couche métier doit utiliser désormais, quand, pourquoi et sur la décision de qui. On n'y fait qu'ajouter. **La lecture retenue d'un document est celle de sa dernière inscription** ; une lecture « a été active » si elle y figure au moins une fois. Il remplace `lecture.active` (retirée par la migration 009) : une seule source, qui ne peut pas se contredire.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique ; donne l'ordre du journal. |
| `document_id` | `bigint` | `1` | Le document dont on choisit la lecture. |
| `lecture_id` | `bigint` | `4` | La lecture retenue ; vide pour dire « aucune lecture retenue » (par exemple pendant qu'on compare deux outils). |
| `raison` | `text` | `aiguillage v2 : les listes encadrées de B lues comme du texte` | Pourquoi ce choix. |
| `decide_par` | `text` | `Stéphane` | Qui a décidé. |
| `fait_le` | `timestamptz` | `2026-12-10 11:00:00+01` | Date de l'inscription. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `document_id` : obligatoire, clé étrangère vers `document(id)`, `ON DELETE RESTRICT`.
- `lecture_id` : facultatif, clé étrangère vers `lecture(id)`, `ON DELETE RESTRICT`.
- **La lecture est une lecture du document** : la clé étrangère porte sur le couple, `FOREIGN KEY (lecture_id, document_id) REFERENCES lecture (id, document_id) ON DELETE RESTRICT`, d'où l'unicité (`id`, `document_id`) ajoutée à `lecture`. Quand `lecture_id` est vide, la clé n'est pas vérifiée (règle de PostgreSQL), ce qui est voulu.
- `raison`, `decide_par` : obligatoires, avec au moins un caractère visible.
- `fait_le` : obligatoire, vaut par défaut l'heure d'insertion.
- **Index** sur `document_id` et sur `lecture_id`.
- **Deux clés étrangères** (précisé après la vérification n° 2) : `lecture_id` seule, `ON DELETE RESTRICT` (c'est elle qui refuse la suppression d'une lecture inscrite), et le couple (`lecture_id`, `document_id`). Le couple est couvert par l'index sur `lecture_id`, qui en est la première colonne.
- **Refusé par la base** : toute modification, toute suppression, `TRUNCATE`.
- **Inscriptions de la reprise** (migration 009) : raison « reprise de lecture.active (migration 009) », auteur `migration 009`, date l'heure d'application de la migration, numérotées dans l'ordre des `id` de lecture.
- **Contrôlé par le code d'insertion** : une lecture incomplète (`nb_pages_lues < document.nb_pages`) n'est jamais inscrite (décision 2).

### Vue `lecture_retenue`

**Rôle.** La lecture retenue de chaque document, lue dans le journal.

```sql
CREATE VIEW lecture_retenue AS
SELECT document_id, lecture_id
FROM (SELECT DISTINCT ON (document_id) document_id, lecture_id
      FROM activation
      ORDER BY document_id, id DESC) derniere
WHERE lecture_id IS NOT NULL;
```

**À savoir.** Un document absent de la vue n'a pas de lecture retenue : jamais inscrit, ou dernière inscription vide.

**Raison des choix.**

- **Un journal plutôt qu'un indicateur** (décision 32) : `active` et `a_ete_active` se déduisent du journal, qui dit en plus quand et pourquoi chaque choix a été fait. Deux colonnes qui pourraient se contredire disparaissent.
- **« Une seule lecture retenue par document » vient de la définition** (la dernière inscription), sans index à tenir.
- **L'ordre par `id`, pas par `fait_le`** : deux inscriptions dans la même transaction ont la même heure ; le numéro, lui, ne se répète jamais.
- **La protection vient de la clé étrangère** : une lecture inscrite ne peut pas être supprimée (`RESTRICT`), sans déclencheur.
- **Dans la couche document** : le journal ne dit que « quel document, quelle lecture ». La raison peut parler d'une relecture, mais le journal ne pointe pas vers elle.

## Au-dessus des couches

### Table `relecture`

**Rôle.** Une décision de l'expert sur un signal : le contrôle s'est trompé, ou l'erreur est réelle, et ce qu'on en fait. Elle est au-dessus des couches (décision 35) : aujourd'hui elle vise les signaux de `controle_document`, demain aussi ceux de `controle_metier`, par une colonne de plus. Une relecture n'est jamais modifiée : une décision révisée est une nouvelle relecture du même signal, et c'est la plus récente qui compte.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `controle_document_id` | `bigint` | `12` | Le signal relu. |
| `decision` | `text` | `erreur_corrigee` | `juste` (le signal était une fausse alerte, l'élément est juste), `erreur_corrigee` (l'erreur est réelle, et corrigée), `erreur_ecartee` (l'erreur est réelle, l'élément ne doit pas servir). |
| `raison` | `text` | `le cadre est une liste d'exclusions, pas un tableau` | Pourquoi. |
| `correction` | `text` | `texte` | Ce qui est juste, quand on peut l'écrire (le bon type, le bon texte, la bonne cible) ; vide sinon. |
| `relecteur` | `text` | `Stéphane` | Qui a relu. |
| `relu_le` | `timestamptz` | `2026-12-10 10:02:00+01` | Date de la relecture. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `controle_document_id` : obligatoire, clé étrangère vers `controle_document(id)`, `ON DELETE RESTRICT`.
- **Quand `controle_metier` viendra** : `controle_document_id` deviendra facultative, comme la nouvelle colonne `controle_metier_id`, avec `CHECK (num_nonnulls(controle_document_id, controle_metier_id) = 1)`. D'ici là, la colonne reste obligatoire : il n'y a qu'une table de contrôles.
- `decision` : obligatoire, `CHECK (decision IN ('juste', 'erreur_corrigee', 'erreur_ecartee'))`.
- `raison`, `relecteur` : obligatoires, avec au moins un caractère visible.
- `correction` : facultative ; si elle est remplie, avec au moins un caractère visible.
- `relu_le` : obligatoire, vaut par défaut l'heure d'insertion.
- **Index** sur `controle_document_id`.
- **Refusé par la base** : toute modification, toute suppression, `TRUNCATE`.

**Raison des choix.**

- **Au-dessus des couches** : la relecture vise les signaux de toutes les couches. Placée dans la couche document, elle devrait un jour pointer vers la couche métier, ce que la couche document s'interdit.
- **Elle vise un signal, jamais directement un élément** : une erreur trouvée sans signal passe par un signal `manuel`. Toutes les relectures se lisent alors de la même façon, et les erreurs silencieuses se comptent.
- **`RESTRICT`** : un signal relu protège sa lecture. Le travail de l'expert ne disparaît jamais avec une lecture.
- **Trois décisions** : elles disent si le contrôle avait raison (mesure des contrôles) et ce que devient l'élément (`erreur_corrigee` ou `erreur_ecartee`). La correction d'un rattachement se fait en place (`rattachement`) ; toute autre correction se fait dans une nouvelle lecture, ou dans la couche métier, qui lit `correction`.
- **`relecteur` en texte** : il n'y a pas encore de table des personnes.

## Migrations

Les tables décrites ici sont créées par des **migrations** : des fichiers SQL numérotés, appliqués dans l'ordre par un petit programme du projet (`src/couverture/migrations.py`), sans outil extérieur.

**Les fichiers.** Ils sont dans `bdd/migrations/`, nommés `NNN_nom.sql` en minuscules (`000_vector.sql`, `001_document_lecture.sql`…). Les numéros vont de 000 à N, sans trou ni doublon ; sinon le programme refuse de continuer.

**La table de suivi `migration_appliquee`.** Elle note chaque migration appliquée : `numero`, `nom`, `empreinte` (SHA-256 du fichier) et `appliquee_le`. Seul `--migrer` la crée, à sa première exécution.

**Les règles.**

- **Une migration appliquée ne se modifie jamais.** Si son fichier a changé (empreinte différente), le programme refuse de continuer et dit lequel. Pour changer une table, on écrit une nouvelle migration.
- **L'empreinte ignore la forme du fichier** : elle se calcule après avoir retiré un éventuel BOM en début de fichier et converti les fins de ligne Windows (CRLF) en LF. Un fichier réenregistré par un éditeur Windows n'est donc pas pris pour une modification.
- **Une transaction par migration**, avec sa ligne de suivi : en cas d'erreur, rien n'est gardé de cette migration, et les suivantes ne sont pas tentées.
- **Un seul `--migrer` à la fois**, grâce à un verrou PostgreSQL (`pg_advisory_lock`).
- **Pas de retour en arrière** pour l'instant.
- **Le code SQL suit ce document** : chaque migration commence par un commentaire qui renvoie aux tables de `SCHEMA.md` qu'elle crée. Les contrôles marqués « contrôlé par le code d'insertion » ne sont pas dans les migrations : ils viennent avec le code qui remplit les tables.

**Les utilisateurs de la base** (décision 39). Deux utilisateurs PostgreSQL, deux usages :

| Utilisateur | Droits | Sert à |
|---|---|---|
| `couverture` | tous (propriétaire des tables) | `--migrer`, l'écriture par le code de l'application |
| `lecteur` | **lire seulement** : `SELECT` sur toutes les tables et vues du schéma `public`, présentes et à venir, `migration_appliquee` comprise ; rien d'autre (ni ajout, ni modification, ni suppression, ni `TRUNCATE`, ni création (sauf les objets temporaires de session, si la session lève sa lecture seule, décision 39) ; ni superutilisateur, ni création de base ou de rôle) | toute lecture de la vraie base, sans exception : `pg` sans option, `pg --etat`, la lecture de la vraie base par `pg --comparer` et par le tableau de bord, et tout script de contrôle de Claude |

Les bases jetables (tests, `--comparer`, tableau de bord) sont créées sur le serveur de test, par son propre administrateur.

- **Deux barrières** : les droits, puis la lecture seule par défaut de toute session de `lecteur` (`default_transaction_read_only = on`). Les droits suffisent ; la seconde barrière couvre une erreur dans les droits, sauf une table étrangère montée exprès (limite connue, décision 40).
- **Le rôle est créé par la migration 011, sans droit de connexion et sans mot de passe** (`NOLOGIN`), seulement s'il n'existe pas encore : un rôle vaut pour tout le serveur, bases jetables comprises. Le droit de connexion et le mot de passe sont donnés par Stéphane, à la main, dans son propre terminal et hors de Claude Code : `ALTER ROLE lecteur LOGIN;` puis `\password lecteur` dans `psql`, qui demande le mot de passe sans l'afficher ni le garder. Le mot de passe est rangé dans `.env` (`COUVERTURE_PG_LECTEUR_MOT_DE_PASSE`). **Aucun mot de passe ne passe par Git.**
- **Jamais de repli** : si le mot de passe de `lecteur` manque, une commande qui ne fait que lire le dit et s'arrête. Elle ne se connecte jamais comme `couverture` à sa place.
- **Contrôle à chaque connexion de lecture** (vérification n° 5, constat A ; complété après les vérifications n° 6 et n° 7, puis par la migration 012) : avant toute lecture, le code demande à la base sept choses :
  - que les réglages de l'utilisateur soient exactement ceux de la migration 011 : `default_transaction_read_only = on` pour toutes les bases, et rien d'autre, ni pour toutes les bases ni pour une base du serveur, quelle qu'elle soit. Tout rôle peut changer ses propres réglages sans aucun droit : ce contrôle passe en premier, pour nommer le réglage en cause ;
  - que la session soit en lecture seule dès l'ouverture ;
  - que l'utilisateur n'ait aucun attribut de rôle autre que le droit de connexion : ni superutilisateur, ni création de base ou de rôle, ni réplication, ni passe-droit sur la sécurité des lignes ;
  - qu'il n'ait aucun droit hors de la liste des droits permis, ci-dessous ;
  - qu'il ne soit propriétaire d'aucun objet ;
  - qu'il ne soit membre d'aucun rôle ;
  - qu'il ne puisse se connecter à aucune autre base que la sienne. Une base où personne ne peut se connecter ne compte pas : connexions interdites (`datallowconn` faux, comme `template0`), ou base invalide, laissée par un `DROP DATABASE` interrompu (`datconnlimit = -2`). Une base limitée à zéro connexion (`CONNECTION LIMIT 0`) compte : son propriétaire ou un superutilisateur peut lever la limite. Chaque base est citée entre guillemets droits, comme le fait PostgreSQL (un `"` du nom est doublé) (vérification n° 11). Ailleurs, ses droits ne sont pas contrôlés et la migration 012 ne s'applique pas (vérification n° 10, constat 4a ; script de serveur 001).

  Sinon, il refuse et s'arrête, en nommant chaque attribut, droit, objet, réglage ou base en cause. Si le contrôle ne peut pas se faire (une erreur de PostgreSQL à l'ouverture de la connexion ou pendant une requête), c'est aussi un refus, qui donne la raison de PostgreSQL sans en deviner la cause. Le nom de l'utilisateur est fixé (`lecteur`) : aucun réglage ne le change. Le contrôle ne dépend d'aucun réglage du rôle ou de la base. La connexion est ouverte avec le chemin de recherche `pg_catalog, pg_temp`, fixé par le code, et les fonctions du contrôle sont qualifiées (`pg_catalog.`). Les délais qui pourraient empêcher le contrôle sont imposés à 0 dans la demande de connexion : tous ceux qu'une session peut régler (unité de temps, contexte `user` ou `backend`), soit `statement_timeout`, `transaction_timeout`, `idle_in_transaction_session_timeout`, `idle_session_timeout`, `lock_timeout`, `tcp_user_timeout`, `tcp_keepalives_idle`, `tcp_keepalives_interval`, `client_connection_check_interval`, `vacuum_cost_delay`, `wal_sender_timeout` et `post_auth_delay`. Pour `tcp_keepalives_idle` et `tcp_keepalives_interval`, 0 veut dire « valeur du système ». La liste est fermée : un test la compare au serveur de test, et un délai nouveau fait échouer la suite ; on ne l'ajoute qu'après avoir vérifié que 0 veut dire « désactivé » pour lui. Sont imposés aussi `client_encoding` à `UTF8` et `local_preload_libraries` vide. Le contrôle des réglages peut ainsi les voir et les nommer (vérification n° 10, constat 3 ; n° 11, constat R1-a). Un refus d'authentification (mot de passe faux, rôle sans droit de se connecter, NOLOGIN) n'est reconnu que sur l'une des lignes complètes connues du message du serveur, qui nomme l'utilisateur demandé : la bibliothèque de connexion (psycopg) ne transmet pas de code d'erreur pour un échec de connexion. Si le serveur parle une autre langue (`lc_messages`, réglage d'un superutilisateur, décision 40), un mot de passe refusé devient un refus ordinaire, avec la raison de PostgreSQL, sans rien affirmer de faux. Après le contrôle, la session reçoit le chemin `public`, fixé lui aussi par le code (décision 40).

  **Les droits permis**, qu'ils soient donnés à `lecteur` ou à tous (`PUBLIC`) :

  | Objet | Droits permis |
  |---|---|
  | base de données | `CONNECT` ; `TEMPORARY`, pour les objets temporaires de la décision 39 |
  | schéma | `USAGE` |
  | table, vue, vue matérialisée, table étrangère, et chacune de leurs colonnes | `SELECT` |
  | séquence | `SELECT` |
  | fonction, procédure | `EXECUTE`, sauf si elle s'exécute avec les droits de son propriétaire (`SECURITY DEFINER`) |
  | type, domaine, langage | `USAGE` |
  | espace de stockage, enveloppe et serveur de données étrangères, paramètre du serveur, grand objet | aucun |

  Le contrôle lit les droits tels que PostgreSQL les enregistre, sans liste de droits d'écriture : tout droit absent de ce tableau est refusé, y compris un droit qu'une version future de PostgreSQL ajouterait. Les droits du propriétaire d'un objet comptent comme donnés.

  Sont exceptés, pour le contrôle des droits comme pour celui de la propriété :
  - les schémas du système (`pg_catalog`, `information_schema`) et ce qu'ils contiennent, parce que PostgreSQL y donne à tous `UPDATE` sur `pg_settings`, ce qui revient seulement à un `SET` ;
  - les objets temporaires, parce que ceux d'une autre session sont inaccessibles et que la connexion contrôlée n'en a encore aucun ; `lecteur` est propriétaire de ceux de ses autres sessions.

  **Limites connues** :
  - un droit d'écriture sur une table du catalogue, donné exprès à `lecteur` par un superutilisateur, ne serait pas vu ;
  - le contrôle est fait à l'ouverture : un droit donné pendant la session n'est pas vu ;
  - un droit donné d'avance (`ALTER DEFAULT PRIVILEGES`) n'est vu qu'à la première connexion qui suit la création de l'objet ;
  - un rôle qui crée un grand objet, ou qui écrit au journal des transactions par `pg_logical_emit_message`, n'a besoin d'aucun droit sur un objet : la migration 012 retire donc à tous (`PUBLIC`) le droit d'exécuter `lo_create`, `lo_creat`, `lo_from_bytea` et les deux formes de `pg_logical_emit_message`. Ce retrait ne vaut que dans la base où la migration s'applique : dans les autres bases du serveur, `lecteur` ne peut pas se connecter : le script de serveur 001 l'en empêche, et le septième contrôle refuse toute lecture si ce n'est plus vrai. Un superutilisateur garde ce droit. Sur un grand objet existant, `lecteur` n'a aucun droit (tant que `lo_compat_privileges` reste à `off`, sa valeur par défaut ; seul un superutilisateur peut le changer, décision 40) : il ne peut pas y écrire (`lo_put`, `lowrite`, `lo_truncate` refusés) ;
  - `pg --comparer` compare les droits d'exécution de ces cinq fonctions seulement : il ne compare pas encore les autres droits ;
  - ce qu'un administrateur monterait exprès (table étrangère, droit sur un schéma temporaire, schéma nommé `pg_temp_…`, déclencheur sur événement, droit sur une table TOAST ou dans une autre base), et le refus causé par un objet temporaire de `lecteur` dans une autre base : décision 40 ;
  - `lecteur` peut changer son propre mot de passe s'il lève sa lecture seule : PostgreSQL le permet à tout rôle. Cela n'écrit pas dans les données, et le contrôle ne le voit pas ; le code, qui a l'ancien mot de passe, ne peut plus se connecter : c'est un refus de lire, pas une écriture (erreur n° 38, décision 40) ;
  - `lecteur` peut donner des droits par défaut sur ses objets à venir (`ALTER DEFAULT PRIVILEGES`) s'il lève sa lecture seule. Le contrôle de la propriété refuse ensuite toute connexion de lecture : c'est un refus de lire, pas une écriture (erreur n° 39, décision 40) ;
  - `NOTIFY` et `pg_current_xact_id()` sont permis, même en lecture seule : ils n'écrivent pas dans les données, mais consomment des ressources du serveur (file des notifications, numéros de transaction) (erreur n° 40, décision 40). `ANALYZE` et `VACUUM` ne lèvent pas d'erreur, mais PostgreSQL ne fait rien (« permission denied … skipping it ») ;
  - `pg_export_snapshot()` est permis : il écrit un fichier temporaire (`pg_snapshots`), effacé à la fin de la transaction ;
  - `LOCK … IN ACCESS SHARE MODE` est permis : il peut retarder un `ALTER` ou un `DROP` de `couverture`, sans rien écrire ;
  - les erreurs de `lecteur` et `RAISE WARNING` (dans un `DO`) écrivent dans le journal des messages du serveur ;
  - les objets temporaires dans `postgres` : cette voie est fermée par le script de serveur 001 ;
  - `session_preload_libraries` et les délais réservés à un superutilisateur (`deadlock_timeout`, `log_min_duration_statement`, `log_min_duration_sample`) ne peuvent pas être imposés dans la demande de connexion : PostgreSQL refuserait alors la connexion de `lecteur`. `lecteur` ne peut pas les poser lui-même ; seul un superutilisateur le peut (décision 40). Les délais réservés n'agissent pas sur le contrôle. Une bibliothèque introuvable dans `session_preload_libraries` fait échouer la connexion avant tout contrôle, sans rien écrire : c'est un refus de lire, qui donne la raison de PostgreSQL sans nommer le réglage (vérification n° 11, constat R1-b).
- Les droits sur les tables à venir sont donnés d'avance (`ALTER DEFAULT PRIVILEGES`) pour les tables que crée `couverture` : une nouvelle migration n'a rien à ajouter pour `lecteur`.

**Les commandes.**

| Commande | Effet |
|---|---|
| `uv run couverture pg` | Vérifie la connexion, la version de PostgreSQL et celle de pgvector. N'écrit rien. **Se connecte comme `lecteur`** (à partir de la migration 011). |
| `uv run couverture pg --etat` | Liste les migrations appliquées (avec leur date), celles en attente, et les problèmes. N'écrit rien : si la table de suivi manque, il le dit et compte toutes les migrations en attente. **Se connecte comme `lecteur`** (à partir de la migration 011). |
| `uv run couverture pg --migrer` | Applique les migrations en attente. Écrit dans la base : jamais sans l'accord de Stéphane. |

**Les migrations prévues.**

| Migration | Contenu | État |
|---|---|---|
| `000_vector.sql` | Activation de l'extension `vector` (sans effet si elle l'est déjà) | écrite |
| `001_document_lecture.sql` | `document`, `lecture` | écrite |
| `002_page_bloc.sql` | `page`, `bloc` | écrite |
| `003_ligne_segment.sql` | `ligne`, `segment`, vue `ligne_numerotee` | écrite |
| `004_section_sommaire.sql` | `section`, `entree_sommaire`, vue `table_des_matieres` | écrite |
| `005_cellule_renvoi.sql` | `cellule`, `renvoi` | écrite |
| `006_document_natif.sql` | `document` : colonnes `producteur`, `createur`, `chiffre` | écrite |
| `007_bloc_source.sql` | `bloc` : colonnes `outil`, `version_outil`, `source_texte` | écrite |
| `008_reponse_marque.sql` | `reponse_outil`, `marque`, vue `mise_en_forme` ; `bloc` : colonne `reponse_outil_id` | écrite |
| `009_controle_relecture.sql` | `activation`, vue `lecture_retenue` ; `lecture` : colonne `active` et index `lecture_une_active` retirés, unicité (`id`, `document_id`) ; la vue du plan (`table_des_matieres`, créée par 004) recréée ; `bloc` : colonne `regle_aiguillage` ; `entree_sommaire.section_id` et `renvoi.section_cible_id` sans `SET NULL` ; `controle_document`, `rattachement`, vue `rattachement_retenu`, `relecture` ; déclencheurs « une lecture ne change plus » | écrite |
| `010_lecture_close.sql` | `lecture` : colonne `transaction` et son déclencheur ; déclencheurs « ajout permis seulement dans la transaction de la lecture » sur `page`, `bloc`, `ligne`, `segment`, `marque`, `cellule`, `section`, `entree_sommaire`, `renvoi` ; `document` et `reponse_outil` ajoutés aux tables qui ne changent plus (décision 38) | écrite |
| `011_lecteur.sql` | rôle `lecteur` (sans droit de connexion), lecture seule par défaut ; `SELECT` sur toutes les tables et vues, présentes et à venir (décision 39) | écrite |
| `012_lecteur_sans_ecriture.sql` | droit d'exécuter `lo_create`, `lo_creat`, `lo_from_bytea` et `pg_logical_emit_message` (deux formes) retiré à tous (`PUBLIC`) dans la base ; aucune table, rien qui vaille pour tout le serveur (décision 40) | écrite |
| `013_meme_lecture.sql` | `bloc`, `ligne`, `cellule`, `renvoi`, `rattachement` : colonne `lecture_id` (et `page_id` pour `ligne`) ; unicités (`id`, `lecture_id`) et clés composées `…_meme_lecture`, `…_meme_page` : une lecture ne vise qu'elle-même, la ligne du titre d'une section est sur sa page (décision 42, erreur n° 12) | écrite |
| `014_reponse_de_son_appel.sql` | `reponse_outil` : colonnes calculées `retenue` et `vise_une_retenue`, unicités `reponse_outil_cle_d_appel` et `reponse_outil_cle_de_page`, clé `reponse_outil_doublon_de_meme_appel`, réglages sans `null` et bornés, formes de nom ; `bloc` : colonnes `document_id`, `numero_page` et `vise_une_retenue`, clés `bloc_reponse_de_sa_page`, `bloc_document_de_sa_lecture` (en fin de transaction) et `bloc_numero_de_sa_page`, index `bloc_lecture_id`, formes de nom ; `page` : unicité (`id`, `lecture_id`, `numero`) ; `lecture` : formes de nom (décision 43, erreurs n° 41, 44, 45, 47, 51 ; corrigée avant d'être appliquée, erreurs n° 52 et 53) | écrite |

**Les scripts de serveur** (`bdd/serveur/`). Ce qui vaut pour tout le serveur ne passe pas par une migration : une migration ne vaut que dans sa base. Un script de serveur est lancé comme superutilisateur, sur chaque serveur : sur la vraie base, par Stéphane lui-même ; dans la CI, par une étape du workflow ; sur le serveur de test, à chaque démarrage (`docker-entrypoint-initdb.d` du service `base_essais`). Ce service lance tout ce que le dossier contient : le dossier ne contient donc que les scripts du tableau, et un test le vérifie. Un script n'est pas suivi par `migration_appliquee` ni comparé par `pg --comparer` : un retour en arrière est vu par le septième contrôle, qui refuse alors toute lecture. On peut le relancer sans effet.

| Script | Contenu |
|---|---|
| `001_lecteur_confine.sql` | `CONNECT` retiré à `PUBLIC` sur `postgres` et `template1`, `TEMPORARY` sur `postgres` (vérification n° 10, constat 4a) |

Une base créée ensuite donne encore `CONNECT` à `PUBLIC`. Les bases jetables le perdent dès leur création (tests, `pg --comparer`) et gardent `TEMPORARY`, comme la vraie base.

**Les tests.** Ceux qui ont besoin de PostgreSQL tournent sur un **serveur de test séparé**, jamais sur celui de la vraie base (erreur n° 14). Un rôle, un droit sur un paramètre ou sur un espace de stockage vaut en effet pour tout le serveur, et les tests en créent.

- **Le serveur.** C'est le service `base_essais` de `docker-compose.yml`, du profil `essais`, lancé par Stéphane, sur le port `127.0.0.1:5434`. Il utilise la même image que la vraie base et garde ses données en mémoire : chaque démarrage donne un serveur neuf. Il porte la marque `cluster_name = couverture-essais`.
- **Ses réglages** ont leurs propres noms (`COUVERTURE_PG_ESSAIS_*`). Les tests ne lisent jamais `COUVERTURE_PG_*`.
- **Le confinement.** Le serveur de test reçoit les scripts de serveur à chaque démarrage. Sans eux, la suite échoue en nommant le script : elle n'est jamais sautée. Ses seules bases sont `postgres`, `template0`, `template1` et les bases jetables (`POSTGRES_DB: postgres`). Chaque rôle d'essai reçoit `CONNECT` sur sa base jetable seulement.
- **Deux garde-fous, sans repli.** Avant toute connexion, le code refuse un hôte et un port de test égaux à ceux de la vraie base, ainsi qu'une liste d'hôtes (virgule) ou un dossier de socket (« / »). Juste après la connexion, la première commande SQL envoyée par le code est la lecture de la marque : sans elle, la connexion est fermée. Les réglages de démarrage de la session et l'authentification passent avant, sans rien écrire (vérification n° 9, constat F). Limites connues : un autre nom de cette machine que `127.0.0.1`, `localhost` et `::1` n'est arrêté que par le second ; des paramètres de test modifiés exprès par du code peuvent passer l'un ou les deux (erreur n° 34).
- **Des identifiants qui ne valent que sur ce serveur** (vérification n° 9). Son administrateur est `essais`, absent de la vraie base. Le code refuse un utilisateur de test égal à celui de la vraie base ou à `lecteur`, et un mot de passe de test égal à celui de `couverture`. Avant toute connexion de test, il refuse aussi un mot de passe vide (libpq en chercherait un dans un fichier pgpass) et toute variable d'environnement dont le nom commence par `PG` (libpq la lirait pour ce que le code ne donne pas). Une connexion de test mal dirigée ne peut donc pas ouvrir de session sur la vraie base.
- **Les bases jetables.** Sur ce serveur, chaque test tourne dans une base jetable, `couverture_test_<aléatoire>`, créée pour lui puis supprimée, même en cas d'échec. Le code refuse de tester sur une base qui ne porte pas ce préfixe.
- **`lecteur` sur ce serveur seulement.** Une fixture lui donne le droit de connexion et le mot de passe de test (`COUVERTURE_PG_ESSAIS_LECTEUR_MOT_DE_PASSE`). Ce mot de passe n'est jamais celui du vrai `lecteur`.
- **Serveur absent.** Les tests de base sont sautés si le serveur de test ne répond pas ou si son mot de passe manque. Jamais la vraie base à la place. **Ils échouent au lieu d'être sautés si `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` (la CI le met) : une suite verte doit prouver que les tests de base ont tourné.**
- **Les outils clients `pg_dump` et `pg_restore`** (de la version du serveur, PostgreSQL 18) sont requis par le test de sauvegarde et de restauration de la 014 (critère R13). S'ils manquent, ce test échoue en le disant : il n'est jamais sauté, comme sous `COUVERTURE_TESTS_BASE_OBLIGATOIRE`. Ils sont installés sur le poste par Stéphane, et dans la CI par une étape du workflow, qu'il écrit.
- **`pg --comparer` et le tableau de bord** construisent leur base de référence sur ce même serveur et lisent la vraie base comme `lecteur`. La comparaison vérifie aussi que les deux serveurs ont les mêmes versions de PostgreSQL et de pgvector. Si le serveur de test est absent, ils disent que la comparaison n'est pas faite.

## Inspirations

La décomposition du document en tables relationnelles, et l'ancrage des sections par page et par position, s'inspirent de la série « Enterprise Document Intelligence » de K. Shi et A. Shi (Towards Data Science). Ce schéma s'en écarte sur quatre points :

- **Le document et sa lecture sont séparés** : un même PDF peut être lu par plusieurs outils, et tout ce qui est extrait (pages, blocs, lignes, plan) est rattaché à une lecture, pas au fichier. On peut comparer deux lectures sans rien perdre.
- **Une table `bloc`** entre la page et la ligne : elle donne le type physique (texte, image, tableau), la zone (en-tête, corps, pied) et l'ordre de lecture, sans rien interpréter.
- **Un plan sans redondance, avec son origine** : le niveau et la fin des sections ne sont pas stockés mais calculés à partir de l'arbre, et chaque section dit quelle source l'a fait reconnaître.
- **Le sommaire imprimé sert de contrôle** : il est gardé à part du plan reconstruit, pour que leurs désaccords restent visibles.

## Décisions

1. **`nb_pages_lues` ≤ `document.nb_pages`** : contrôlé par le code d'insertion. Une contrainte `CHECK` ne peut pas comparer deux tables ; un déclencheur (trigger) le pourrait, mais ajouterait une logique cachée dans la base. À revoir si d'autres outils que le code écrivent dans la base.
2. **Une lecture incomplète n'est jamais active** (`nb_pages_lues < nb_pages` interdit avec `active = true`) : contrôlé par le code, pour la même raison. Depuis la migration 009 : une lecture incomplète n'est jamais inscrite au journal `activation`.
3. **Relire avec le même outil et la même version est permis** : pas de contrainte unique sur (`document_id`, `outil`, `version_outil`) ; `lu_le` distingue les lectures.
4. **Suppression** : `RESTRICT` entre `document` et `lecture` ; `CASCADE` de `lecture` vers `page` et de `page` vers `bloc`, car pages et blocs font partie d'une lecture. Les tables métier pointeront vers la couche document avec `RESTRICT`, pour qu'on ne puisse pas supprimer une lecture dont la couche métier se sert.
5. **Contenu des blocs** : le texte dans la table `ligne` ; les cases de tableau dans la table `cellule` ; rien pour les images.
6. **`lecture.methode`** : la règle qui décide du découpage en blocs, de leur ordre et de leur zone est notée pour chaque lecture.
7. **`page.rotation`** : gardée pour chaque page ; les dimensions et les coordonnées sont celles de la page affichée.
8. **La ligne est l'unité de citation** ; son texte est gardé tel que lu, et toute correction (mots coupés recollés…) se fait dans la couche métier.
9. **On ne stocke pas ce qu'on peut calculer** : le numéro de ligne dans la page vient de la vue `ligne_numerotee`, qui ne numérote que le corps.
10. **Lignes vides non enregistrées** ; rangs sans trou, contrôlés par le code.
11. **Seuls les blocs `texte` ont des lignes.**
12. **Segments facultatifs, signalés par `lecture.avec_segments`** ; si elle est vraie, chaque ligne d'un bloc `natif` a des segments, et seules celles-là en ont (décision 28) ; repérés par position dans le texte de la ligne, sans recopier le texte ; sans chevauchement et couvrant toute la ligne.
13. **`gras` et `italique` gardés** comme information de la lecture ; leur règle de déduction est notée dans `lecture.methode`.
14. **Couleur facultative** ; sa règle de conversion en `#RRGGBB` est notée dans `lecture.methode`.
15. **Sections situées par page et hauteur du haut du titre**, toujours ; la ligne du titre seulement si on la retrouve, et alors sur la même page.
16. **Ni niveau ni fin de section stockés** : calculés par la vue `table_des_matieres`. `page_fin` est la page où commence la section suivante, sans correction.
17. **`origine` : une seule source, la principale**, parmi neuf valeurs.
18. **Le sommaire imprimé est une table à part**, rattachée au plan quand on retrouve la section (une entrée au plus par section) ; la page annoncée est gardée telle qu'imprimée, et facultative ; une entrée sur plusieurs lignes pointe vers la première.
19. **Cellules** : une case par position, cases fusionnées enregistrées une fois (en haut à gauche) ; cases vides enregistrées avec un texte vide ; grille sans trou, contrôlée par le code.
20. **La cellule est l'unité de citation dans un tableau**, comme la ligne dans le texte.
21. **Renvois explicites seulement**, ancrés par position sur la ligne où ils commencent ; `debut` et `fin` repèrent la cible seule ; les renvois de sens relèvent de la couche métier.
22. **Renvois externes** : seul leur texte est gardé, sans cible dans le document. Seuls les renvois de type `section` ou `annexe` peuvent être rattachés à une section.
23. **Chaque clé étrangère est indexée**, directement ou par une unicité qui commence par elle (voir « Règles générales »).
24. **Les textes ont au moins un caractère visible** (`nom_fichier`, `outil`, `version_outil` et `methode` de la lecture, `outil` et `version_outil` du bloc, `segment.police`, et `section.numero`, `entree_sommaire.numero` et `entree_sommaire.page_annoncee` quand ils sont remplis) : une valeur faite seulement d'espaces est refusée.
25. **Les coordonnées, dimensions et tailles sont des nombres finis** (ni `NaN` ni `Infinity`), dans toutes les colonnes `double precision` (voir « Règles générales »).
26. **Le chemin du fichier sur le disque n'est pas stocké.** C'est l'empreinte, pas l'emplacement, qui identifie le document ; un même fichier peut se trouver à plusieurs endroits, ou être déplacé. Seul `nom_fichier` est gardé, à titre de renseignement.
27. ~~**PDF natifs seulement.** Un PDF scanné est refusé, même s'il a une couche de texte invisible ajoutée par une reconnaissance de caractères : son texte n'est pas celui du contrat, mais ce qu'un logiciel a cru y lire, et une citation « mot pour mot » n'aurait plus de sens. Le contrôle est fait sur la lecture, avant tout enregistrement (une anomalie refuse toute la lecture) :~~ **Remplacée par la décision 28.** Seuls le refus du PDF à mot de passe et l'acceptation du PDF protégé contre la copie restent en vigueur. Les règles qui s'appliquaient :

    | Cas | Effet |
    |---|---|
    | Le PDF exige un mot de passe pour s'ouvrir | refusé |
    | Une page porte du texte invisible (mode de rendu « invisible », celui qu'ajoute une reconnaissance de caractères) | refusé : « page 3 : texte invisible, PDF scanné ? » |
    | Une image couvre la page (au moins 90 % de sa surface) et aucun texte n'y est lisible | refusé : « page 3 : une image couvre la page et aucun texte n'est lisible, PDF scanné ? » |
    | Une page sans texte ni image pleine page (page blanche, couverture dessinée) | accepté, signalé |
    | Une image pleine page avec du texte lisible (image de fond) | accepté, signalé |
    | Un PDF protégé contre la copie, qui s'ouvre sans mot de passe | accepté, avec `chiffre = true` |

    ~~Les règles sont choisies pour ne refuser aucun PDF natif : sur nos quatre conditions générales, toutes natives, « une page sans texte » aurait refusé deux d'entre elles (couverture, pages blanches), et « une image pleine page » une (images de fond sous le texte). Le producteur et le créateur figurent dans les messages comme indice, jamais comme règle. Les cas signalés sont affichés par la commande, pas enregistrés : ils se retrouvent à partir de la base (une page sans ligne ni cellule ; un bloc `image` qui couvre la page), à condition que le lecteur enregistre chaque image comme un bloc `image`.~~
28. **Tous les types de PDF, lus en deux passes, un outil par bloc.** Elle remplace la décision 27.

    **Raison.** Le PDF C, fabriqué avec un logiciel de mise en page, contient 7 pages qui sont des images portant une couche de texte invisible (une reconnaissance de caractères faite avant nous). « Natif » est donc la propriété d'un morceau de page, pas d'un fichier. Refuser ces PDF ferait perdre des pages entières du contrat (conditions d'assurabilité, dispositions en cas de sinistre, résiliation) ; les accepter en bloc mêlerait, sans le dire, le texte du PDF et ce qu'un logiciel a cru y lire.

    **Les deux passes.**
    - **Première passe, gratuite** : chaque page est analysée au niveau des blocs (texte visible, texte invisible, images et leur surface), pour comprendre comment elle est construite et choisir l'outil de chaque bloc. Une page est au moins un bloc, elle-même, même entièrement scannée. L'outil et les règles de cette passe sont ceux de la lecture (`lecture.outil`, `lecture.methode`).
    - **Seconde passe** : chaque bloc est lu par l'outil choisi, puis, si les contrôles le jugent mauvais, par l'outil suivant de la cascade. Le bloc garde l'outil retenu, et un seul (`bloc.outil`, `bloc.version_outil`). Le bloc dit d'où vient son texte (`bloc.source_texte` : `natif`, `invisible` ou `reconnu`) ; `type_bloc` ne change pas.

    **Tout est lu à l'ingestion.** Les conditions générales sont des documents connus, mis à jour en général une fois par an : chaque document est lu en entier quand on l'ajoute à la base, avec tous les outils dont il a besoin. Rien n'est lu au moment d'une question.

    **Les outils de lecture, en cascade.** Chaque bloc est d'abord lu par l'outil le plus simple. On passe à l'outil suivant seulement quand des contrôles automatiques montrent que le résultat est mauvais : PyMuPDF (le texte du PDF), puis PaddleOCR-VL (reconnaissance en local, gratuite), puis Mistral OCR (payant). Avant tout envoi à Mistral, une estimation du coût est annoncée et l'accord de Stéphane attendu. Un bloc encore mauvais après Mistral OCR est enregistré avec le meilleur résultat obtenu, et signalé pour être relu. `bloc.outil` est l'outil retenu. Chaque appel à un outil de reconnaissance est gardé, réussi ou non (table `reponse_outil`) : on voit pourquoi on est passé au suivant, et un index unique de la base interdit de garder deux réponses réussies pour un même appel ; on ne paie jamais deux fois.

    Une page qui a un bloc à reconnaître est donnée en entier à l'outil de reconnaissance (Mistral OCR compte son prix par page) : une page n'est reconnue qu'une fois par outil. Le contrôle, lui, se fait bloc par bloc ; on ne garde que les blocs rendus dans les zones à reconnaître, le reste de la page étant lu en natif.

    **Les contrôles qui font passer à l'outil suivant** (seuils provisoires : ils sont vérifiés sur nos quatre conditions générales avant d'entrer dans le code, avec pour critères qu'aucun bloc natif des PDF A, B et D ne passe à PaddleOCR-VL, et que les 7 pages scannées du PDF C y passent) :

    | N° | Contrôle | Passe à l'outil suivant si |
    |---|---|---|
    | | **De PyMuPDF à PaddleOCR-VL** | |
    | P1 | Image sans texte visible par-dessus : PP-OCR lit la page une fois, et l'on regarde ses lignes dans le rectangle de l'image | au moins une ligne de confiance ≥ 0,60 : l'image est reconnue (cascade normale) ; sinon elle reste un bloc `image`, sans source de texte |
    | P2 | Texte invisible sur la page | il y en a : c'est un scan, et la couche invisible n'est pas fiable |
    | P3 | *Retiré le 2026-12-04* (caractères illisibles : voir plus bas) | — |
    | P4 | Lettres isolées en suites (« C o n diti o n s ») : mots reconstitués d'après leur position sur la page | plus de 5 % des mots font partie d'une suite d'au moins 3 lettres isolées |
    | | **De PaddleOCR-VL à Mistral OCR** | |
    | V1 | Confiance de PP-OCR sur les lignes du bloc | moyenne sous 0,90, ou une ligne sous 0,60 |
    | V2 | Lettres isolées | plus de 5 % des mots |
    | V3 | Désaccord de lecture entre PaddleOCR-VL et PP-OCR dans le bloc, une fois écartés les écarts seulement typographiques (apostrophe, ligature), les mots coupés en fin de ligne et les mots seulement rangés ailleurs | un seul suffit |
    | V4 | Boucle : la même suite de 5 mots répétée au moins 3 fois | une seule suffit (les modèles de vision se mettent parfois à répéter) |
    | V5 | Nombre de mots de PaddleOCR-VL comparé à PP-OCR | écart de plus de 10 % (du texte oublié ou inventé) |
    | V6 | Lignes de PP-OCR qu'aucun bloc de PaddleOCR-VL ne couvre | plus de 5 % des lignes de la page |
    | | **Après Mistral OCR** | |
    | M1 | V2, V4 et V5, et la confiance que rend Mistral | sous les seuils : le bloc est signalé, sans autre outil |

    **Le texte des images est lu.** Une image peut porter du texte du contrat que le PDF n'écrit nulle part ailleurs : dans le PDF C, les pages d'intercalaire (1, 11, 41) sont des photos portant le titre du chapitre, seule trace de ce titre. Pour ne pas passer chaque logo ou pictogramme à PaddleOCR-VL (46 s par page), PP-OCR (2 s) regarde d'abord s'il y a du texte dans l'image (P1) ; seulement si oui, la cascade normale suit. Le texte trouvé devient un bloc `texte` `reconnu` posé à l'endroit de l'image, qui reste un bloc `image`. L'appel à PP-OCR est gardé dans `reponse_outil`, comme tout appel à un outil de reconnaissance.

    **Le texte reconnu est anonymisé comme le texte natif** : le texte d'un logo est souvent le vrai nom de l'assureur.

    **P1 et P4 ont été réécrits après une première vérification (2026-12-03, `docs/METRIQUES.md`).** Lus à la lettre, ils faisaient passer en reconnaissance tout logo (P1) et des blocs natifs justes (P4 : une puce de la police Wingdings, l'abréviation « p » de page) ; P2 avait trouvé les 7 scans de C sans erreur, P3 ne s'était jamais déclenché. Les règles réécrites sont à vérifier sur des conditions générales jamais vues : A, B, C et D ont servi à trouver les causes.

    **P3 a été réécrit après la vérification par blocs sur E, F et G (2026-12-03, `docs/METRIQUES.md`).** P1 et P4 réécrits y ont tenu ; P3, lu à la lettre, envoyait en reconnaissance 789 blocs natifs de E, tous à cause de signes de liste : la puce carrée de la police Wingdings (zone privée d'Unicode) et un caractère de contrôle qui sert d'espacement juste avant ou après elle. Un signe illisible isolé est le plus souvent un signe de mise en page ; une police sans table de correspondance abîme des mots entiers, ou des caractères au milieu des mots. U+FFFD compte toujours : il ne sert jamais à la mise en page, il dit qu'un caractère n'a pas pu être décodé. La règle a été mise au point sur E seulement (0 bloc déclenché, contre 867 avant) ; elle est à vérifier sur des conditions générales jamais vues, avec des listes à puces et au moins un PDF en partie scanné, P2 n'ayant encore été éprouvé que sur C.

    **P3 a été retiré après la vérification sur H, I et J (2026-12-04, `docs/METRIQUES.md`).** Sur dix conditions générales (A à J), il n'a jamais trouvé un texte réellement abîmé. Il ne s'est déclenché que sur des pictogrammes tirés de polices de symboles : 789 blocs de E (puces Wingdings), puis 144 blocs de H (une punaise Webdings, placée dans les phrases), tous propres. Le défaut qu'il visait, une police sans table de correspondance qui rend des lettres fausses, n'est présent dans aucune de ces conditions générales. On ne peut donc ni vérifier la règle ni régler ses seuils, et chaque réglage a été démenti par la série suivante.

    **Limite connue, acceptée** : une page native dont une police rend des lettres fausses serait lue en natif, sans reconnaissance. Une telle police donne souvent aussi des lettres isolées en suites (P4), mais ce n'est pas vérifié. Si une condition générale montre ce défaut, une règle sera écrite d'après elle, puis vérifiée sur d'autres conditions générales jamais vues.

    **Le désaccord est un signal, pas un choix.** Sur les vrais scans du PDF C, aucun des deux outils locaux n'a plus souvent raison que l'autre (9 désaccords tranchés en faveur de chacun, sur 18 ; mesure du 2026-12-03, référence `data/lecture/verite-desaccords-pdf-c.prive.json`). On ne choisit donc pas l'un d'eux : un bloc où ils ne sont pas d'accord passe à Mistral OCR, avec estimation du coût et accord de Stéphane. Après Mistral OCR, une lecture partagée par deux outils sur trois est retenue ; sinon le bloc est signalé pour être relu.

    **Le texte invisible déjà présent** n'est pas pris comme texte par défaut : celui du PDF C est mauvais (« C o n diti o n s »), et ces pages sont reconnues par l'outil de reconnaissance. Il peut servir à placer les lignes reconnues (table `ligne`). La source `invisible` reste prévue pour le jour où l'on saura mesurer la qualité d'une couche invisible.

    **Ce qui reste.** Un PDF qui exige un mot de passe pour s'ouvrir est refusé : on ne peut rien en lire. Un PDF protégé contre la copie est accepté, avec `chiffre = true`. Une citation tirée d'un bloc qui n'est pas `natif` n'est pas le texte du PDF mais ce qu'un outil y a lu : sa source le dit, et la couche métier en tiendra compte.

29. **Chaque appel à un outil de reconnaissance est gardé, avec sa réponse telle que reçue** (table `reponse_outil`) : ses réglages, son matériel, sa durée, son prix et son éventuelle erreur. Toutes les tentatives restent, réussies ou non ; rien n'est remplacé. La réponse est rattachée au document et au numéro de page, pas à une lecture : elle survit aux lectures et sert de cache. « Ne jamais payer deux fois » est un verrou de la base : un index unique partiel sur (`document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil`, `reglages`), limité aux réponses réussies et retenues ; une seconde réussite payée quand même est gardée, marquée doublon (`doublon_de`), avec son prix. Une page blanche reconnue est une réussite : un contenu, un Markdown vide. Pour que ce verrou joue, les réglages sont toujours écrits en entier et sous forme normalisée : `jsonb` garantit la forme (ordre des clés, espaces, écriture des nombres), le code d'insertion garantit le sens (types, valeurs par défaut écrites, Unicode NFC, pas de `null`), et deux `CHECK` de la base en vérifient une partie. Chaque bloc reconnu dit de quelle réponse il vient (`bloc.reponse_outil_id`). Les lignes et les marques en sont tirées par des règles notées dans `lecture.methode`, et peuvent être refaites sans relancer l'outil.
30. **Le Markdown est gardé tel que lu, et repris comme indice.** Il est gardé tel que reçu dans `reponse_outil.markdown` ; ses titres, son gras, son italique et ses listes sont repérés sur les lignes dans la table `marque`. `ligne.texte` garde le texte imprimé, sans les signes. Règle symétrique de celle des segments : seules les lignes d'un bloc `natif` ont des segments, seules celles d'un bloc `reconnu` ont des marques, une ligne d'un bloc `invisible` n'a ni l'un ni l'autre. La vue `mise_en_forme` réunit segments et marques pour la lecture.

31. **Une lecture ne change plus, et la base le garantit** (9 déc. 2026, Stéphane). Un nouvel aiguillage ou une nouvelle règle donne une nouvelle lecture ; l'ancienne reste pour comparer. Des déclencheurs refusent toute modification des tables d'une lecture (`page`, `bloc`, `ligne`, `segment`, `marque`, `cellule`, `section`, `entree_sommaire`, `renvoi`, et `lecture` elle-même), sans aucune exception. Le choix de la lecture utilisée s'inscrit dans le journal `activation` (décision 32) ; un rattachement faux (`entree_sommaire.section_id`, `renvoi.section_cible_id`) se corrige par une correction ajoutée dans `rattachement`, la dernière faisant foi (vue `rattachement_retenu`). Une ligne de ces tables ne se supprime qu'en cascade, avec toute sa lecture ; `TRUNCATE` est refusé. Exception assumée à la décision 1 : voir « Une lecture ne change plus ».
32. **Désactiver plutôt que supprimer, par un journal des activations** (9 déc. 2026, Stéphane). Le choix de la lecture utilisée est inscrit dans le journal `activation`, où l'on ne fait qu'ajouter : la lecture retenue d'un document est celle de sa dernière inscription (vue `lecture_retenue`), et une lecture « a été active » si elle y figure. `lecture.active` est retirée (migration 009) : une seule source, qui dit en plus quand, pourquoi et sur la décision de qui. Une lecture inscrite ne peut pas être supprimée (clé étrangère `RESTRICT`). Une lecture ratée, jamais inscrite, peut être supprimée avec tout ce qu'elle a produit, signaux compris, sauf si un de ses signaux a été relu.
33. **`bloc.regle_aiguillage` : la branche qui a décidé du type du bloc**, obligatoire. La version de la règle est notée une fois, dans `lecture.methode`. Le nom est gardé, pas le contenu : la règle peut changer après l'essai de Docling sans rien figer dans la base.
34. **Une table de contrôles par couche** : `controle_document` ne vise que des éléments de la couche document (une colonne par sorte de cible, `num_nonnulls(...) = 1`) ; la couche métier aura `controle_metier`. Seuls les signaux sont enregistrés ; la liste des contrôles appliqués est dans `lecture.methode`. Une erreur trouvée par une personne sans signal passe par un signal `manuel` : leur nombre mesure les erreurs silencieuses.
35. **La relecture est au-dessus des couches** (`relecture`) : elle vise les signaux de toutes les couches, jamais directement un élément. Une couche pointe vers une couche plus basse, jamais vers une plus haute. Une relecture n'est jamais modifiée ni supprimée, et protège sa lecture (`RESTRICT`).
36. **Les règles sont versionnées dans le code**, comme les consignes : une version écrite dans le code de chaque règle (aiguillage, contrôles), son empreinte notée dans un manifeste, et un test qui échoue si le code change sans que la version monte. Le commit seul ne suffit pas : un essai peut tourner sur du code non commité. **Construit le 10 déc. 2026** : registre `src/couverture/document/regles/__init__.py` (une règle = un module, qui déclare `FICHIERS`, les modules de code partagé dont il dépend, couverts par l'empreinte) ; manifeste `config/versions_regles.json` ; archive `docs/regles/<règle>/<version>/`, jamais réécrite ; vérification par `couverture versions` (donc la CI) et par un test. **L'enregistrement refuse** une lecture dont une règle a un code qui ne correspond pas au manifeste, ou que `methode` ne cite pas avec sa version (`LectureLue.regles`, `versionnage.verifier_lecture`).
37. **L'hésitation d'une règle est un signal** (`controle_document`, règle `aiguillage-hesitant`, second choix dans `detail`), pas une colonne de `bloc`.
38. **Une lecture enregistrée ne se complète pas ; une réponse d'outil et un document ne changent pas** (10 déc. 2026, Stéphane, après la vérification n° 2, `docs/VERIFICATIONS.md`). Tout ce qu'une lecture produit est écrit dans la transaction qui la crée ; ensuite, la base refuse d'y ajouter quoi que ce soit (colonne `lecture.transaction`). Une réponse d'outil, payée ou non, ne se modifie ni ne se supprime. Un document ne se modifie pas. Choisie parmi trois approches (tout interdire ; interdire sauf des colonnes de `document` ; autoriser en le disant) : aucune colonne de `document` n'a de raison de changer, et autoriser laisserait l'audit au code seul, contre la décision 31. Ce que cela rend impossible : compléter une lecture interrompue (elle se refait en entier, les réponses payées étant réutilisées) et corriger une valeur sans migration (issue de secours : « Une lecture ne change plus »). Spécifiée le 10 déc. 2026 ; migration 010 vérifiée (n° 3), puis appliquée le 10 déc. 2026 à 21 h 46, heure de Paris (20 h 46 UTC).
39. **Un utilisateur qui ne peut que lire** (`lecteur`), pour toute lecture de la vraie base, sans exception (11 déc. 2026, Stéphane, après l'erreur connue n° 13 : un contrôle de Claude a tourné sur la vraie base sans la lecture seule prévue). Une discipline (« penser à mettre la session en lecture seule ») ne suffit pas pour une règle de sécurité : c'est la base qui refuse, même à un script mal écrit. Le rôle est créé par la migration 011, sans mot de passe ; Stéphane lui donne le droit de connexion et son mot de passe à la main, hors de Claude Code (`\password`). Seule exception : les objets temporaires de session (tables, vues, séquences, fonctions), permis par PostgreSQL à tout utilisateur, et **seulement si la session lève d'abord sa lecture seule** (`SET default_transaction_read_only = off`) : sous la lecture seule par défaut, PostgreSQL les refuse aussi (vérification n° 4, constats d et e). Ils ne touchent aucune donnée et disparaissent à la fin de la session (réserve : un déclencheur sur événement monté exprès pourrait écrire quand ils sont créés ; limite connue, décision 40). Spécifiée le 11 déc. 2026 ; migration 011 vérifiée (n° 4), puis appliquée le 11 déc. 2026 à 14 h 13, heure de Paris (13 h 13 UTC).
40. **Ce que `lecteur` protège, et ce qu'il ne protège pas** (12 déc. 2026, Stéphane, après la vérification n° 8). `lecteur` protège la vraie base contre les erreurs des scripts et des commandes : une écriture lancée par erreur, une commande qui se trompe d'utilisateur, un script de contrôle mal écrit (erreur connue n° 13). Il ne protège pas contre un administrateur (`couverture` ou un superutilisateur) qui prépare exprès la base pour que `lecteur` écrive : cet administrateur peut déjà écrire lui-même. Il protège contre l'écriture, pas contre un refus de lire.

    Le contrôle à chaque connexion de lecture vérifie donc l'état de `lecteur` : lecture seule, attributs, droits, propriété, appartenance. Il ne cherche pas dans la base tous les mécanismes qu'un administrateur pourrait monter. Ce que permettrait un tel geste, sans que le contrôle le voie, est une limite connue rattachée à cette décision :
    - une table étrangère qui mène, sous un autre nom, à une base du serveur : la lire écrit, même en lecture seule, et la seconde barrière ne couvre pas ce cas ;
    - un droit sur le schéma temporaire d'une autre session, ou un schéma permanent nommé `pg_temp_…` : le contrôle les excepte d'après leur nom ;
    - un déclencheur sur événement qui écrit quand `lecteur` crée un objet temporaire (décision 39) ;
    - un droit sur une table TOAST, où PostgreSQL refuse d'écrire directement ; un droit dans une autre base du serveur, qui n'écrit rien dans la base contrôlée.

    Une limite ne demande aucun geste d'administrateur : un objet temporaire de `lecteur` dans une autre base du serveur fait refuser la connexion tant que sa session reste ouverte. C'est un refus de lire, pas une écriture.

    Le contrôle lui-même ne doit dépendre d'aucun réglage : il lit le catalogue avec un chemin de recherche fixé par le code et des fonctions qualifiées (`pg_catalog.`), quels que soient les réglages du rôle ou de la base. C'est une bonne pratique de PostgreSQL, peu coûteuse (vérification n° 8, constat N1).

    État de la vraie base le 12 déc. 2026 (relevé comme `lecteur`) :
    - extensions `plpgsql` et `vector` seulement ;
    - aucun déclencheur sur événement ;
    - aucun serveur, table étrangère ou correspondance d'utilisateur ;
    - aucun droit modifié sur un schéma temporaire ou une table TOAST.

    Y ajouter un de ces mécanismes serait une décision, à inscrire ici.

41. **`lecteur` ne peut rien écrire, et le code le vérifie à chaque connexion** (16 déc. 2026).

    **Ce que je décide.** `lecteur` peut lire, jamais écrire. Ce sont d'abord les droits de la base qui l'en empêchent :
    la migration 012 ferme les portes à l'intérieur de la base `couverture` (grands objets, journal des transactions),
    et le script de serveur 001 l'empêche d'entrer dans les bases voisines (`postgres`, `template1`).

    **Comment je le vérifie.** À chaque connexion de lecture, le code contrôle que `lecteur` est toujours dans cet état
    (sept contrôles, décision 39). Si une porte s'est rouverte, la lecture est refusée et le message dit pourquoi.
    La base ferme les portes ; le code vérifie qu'elles sont fermées.

    **Ce que j'accepte de ne pas fermer.** Quelques limites restent (erreurs n° 38 à 40) : `lecteur` peut changer son
    propre mot de passe, ou poser des droits par défaut sur ses objets à venir, ce qui l'empêche ensuite de lire ; il
    peut aussi envoyer des notifications ou consommer des ressources du serveur. Aucune n'écrit dans les données. Les
    autres demandent un geste exprès d'un administrateur (décision 40).

    **Pourquoi c'est suffisant.** Des vérifications indépendantes (n° 4 à 8, puis 10 et 11) ont cherché d'autres voies
    d'écriture. La dernière n'a plus trouvé que des messages imprécis, tous corrigés. Je m'arrête ici, selon ma règle
    d'arrêt.

42. **Une lecture ne vise qu'elle-même, et la base le tient par ses clés** (16 déc. 2026, Stéphane, pour fermer l'erreur n° 12). Option A : `lecture_id` dans chaque table qui vise un élément d'une lecture, et `page_id` dans `ligne`, écrits par le code d'insertion ; des clés étrangères composées, plutôt qu'un déclencheur. La règle tient sans le gel de la 009, couvre aussi les modifications et se lit dans le schéma. La même mécanique tient la page de la ligne du titre d'une section, de même gravité et dans la Partie 1. Les tables étaient vides : c'était le moment le moins cher.

43. **Une réponse ne sert qu'à son appel, et la base le tient par ses clés** (18 déc. 2026, Stéphane, après la vérification n° 13, pour fermer les erreurs n° 41, 44, 45, 47 et 51). Mêmes moyens que la décision 42 : des colonnes calculées (`retenue`, `vise_une_retenue`) et des clés étrangères composées, en `MATCH SIMPLE` avec toutes les colonnes obligatoires sauf le lien. Le nom d'un outil s'écrit « outil-version », avec un découpage unique, et une lecture qui ne vient pas d'un outil suit la même forme (`annotation-humaine` et la version du guide d'annotation, sans nom de personne). Les réglages sont bornés en taille (1024 octets binaires) plutôt que remplacés par une empreinte : une empreinte du texte affaiblit le verrou (`200` et `200.0`), et une empreinte de PostgreSQL n'est pas garantie d'une version à l'autre. Les réglages ne gardent que leurs écarts aux valeurs par défaut de la version, sauf pour un service distant, qui garde chaque paramètre envoyé. Les tables sont vides : c'est le moment le moins cher. **Corrigée avant d'être appliquée** (18 déc. 2026, Stéphane, après la vérification n° 14) : la borne mesure la valeur refaite (`pg_column_size(reglages::text::jsonb)`, erreur n° 52), et `bloc_document_de_sa_lecture` est vérifiée en fin de transaction, sans cascade (erreur n° 53) ; deux règles générales en découlent : une suppression ne dépend pas de l'ordre des déclencheurs de clé, et aucune règle ne dépend de la forme rangée d'une valeur.

## Questions ouvertes

- **Relire une seule page, sans relire tout le document** (9 déc. 2026, Stéphane : à faire, plus tard). Une lecture pourra être partielle (seulement les pages relues), et le journal `activation` se tiendra par page : (document, numéro de page, lecture). Choix déjà faits : **le plan, le sommaire et les renvois restent ceux de la lecture complète** (un contrôle signale un titre de section ou un renvoi posé sur une page remplacée) ; **une lecture partielle s'appuie sur une lecture complète précise** (colonne `lecture_de_base`), et une page ne se remplace que dans un document qui a déjà une lecture complète retenue. À spécifier dans une migration après 009.
- **L'en-tête d'une case** : `cellule.entete` dit seulement « case d'en-tête : oui ou non ». Il ne dit ni s'il s'agit d'un en-tête de rangée ou de colonne, ni lequel s'applique à une case ; la mesure v3 a montré que c'est là que les outils se trompent (précision 14 bis). La forme attend l'essai de Docling (étape 7 du plan), qui dira ce que l'outil donne lui-même.
- **Les lectures déjà enregistrées** : la migration 009 inscrit au journal chaque lecture active (raison « reprise de lecture.active (migration 009) »). Elle ne vérifie pas que la lecture est complète : avant 009, la décision 2 n'était contrôlée que par le code, et une lecture active incomplète serait donc inscrite (sans effet : la base était vide quand 009 a été appliquée, le 10 déc. 2026). **Erratum (10 déc. 2026, vérification indépendante n° 2, `docs/VERIFICATIONS.md`)** : cette phrase annonçait la raison « reprise de `lecture.active`, migration 009 » ; la migration, déjà appliquée, écrit « reprise de lecture.active (migration 009) ». Une migration appliquée ne se modifie jamais : c'est ici la spécification qui s'aligne sur le code, à l'inverse de l'habitude. Une lecture inactive qui a servi autrefois n'y figure pas, et reste donc supprimable. À regarder dans la base avant d'appliquer 009.
- **Où vont les corrections de l'expert** : `relecture.correction` les écrit en clair ; la couche métier dira comment elle les lit.

- **Un tableau coupé sur deux pages** forme deux blocs `tableau`, un par page : comment les relier (même tableau, rangées qui se suivent, en-têtes répétés ou non).
- **Les PDF inconnus déposés par un utilisateur** (par exemple ses conditions particulières) : quand et comment les lire, sachant qu'ils ne sont pas connus à l'avance et qu'un utilisateur attend la réponse. Tout est lu à l'ingestion pour les conditions générales (décision 28) ; ce cas-là reste à décider.
- **Les renvois vers un tableau ou une page** ne sont pas rattachés à leur cible : il n'y a ni `bloc_cible_id` ni `page_cible_id`. Seul `cible_texte` est gardé. À revoir si la couche métier en a besoin.
