# Schéma de la base PostgreSQL

Ce document est la spécification de la base. Chaque table y est décrite avant d'être créée : son rôle, ses colonnes, ses contraintes et la raison des choix. Une table n'est utilisée qu'une fois validée.

## Principe : quatre couches

| Couche | Ce qu'elle décrit | État |
|---|---|---|
| 1. Document | La forme des PDF : fichiers, lectures, pages, blocs, lignes, segments, cellules, plan, sommaire, renvois | créée (migrations 000 à 005) |
| 2. Métier | Le catalogue des risques, les clauses, leurs phrases et leurs embeddings, le vocabulaire et ses synonymes, les liens entre clauses et risques | à venir |
| 3. Contrat client (fictif) | L'assuré, son édition des conditions générales, ses conditions particulières et ses avenants | à venir |
| 4. Sinistres | La déclaration, les faits avec leur preuve, la décision | à venir |

Chaque couche s'appuie sur les couches inférieures. La couche document ne sait rien des contrats : elle décrirait de la même façon un PDF qui n'a rien à voir avec l'assurance.

## Règles générales

Ces règles valent pour toutes les tables ; les tests de schéma les vérifient sur la base migrée.

- **Chaque clé étrangère est indexée**, directement (un index dont elle est la première colonne) ou par une unicité qui commence par elle (par exemple `UNIQUE (lecture_id, numero)` indexe `page.lecture_id`). Un index partiel (`… WHERE …`) ne compte pas, puisqu'il ne couvre qu'une partie des lignes. Sans index, chaque suppression en cascade et chaque recherche « les pages de cette lecture » parcourrait toute la table.
- **Une coordonnée, une dimension ou une taille est un nombre fini** : ni `NaN` (« pas un nombre »), ni `Infinity`. Cela concerne toutes les colonnes `double precision` : `page.largeur`, `page.hauteur`, les coordonnées de `bloc`, `ligne` et `cellule`, `segment.taille` et `section.y`. Le contrôle s'écrit avec la borne habituelle, par exemple `CHECK (x0 >= 0 AND x0 < 'Infinity')`. La seconde condition est indispensable : pour PostgreSQL, `NaN` est plus grand que tous les nombres, et passerait seul `x0 >= 0` comme `x0 <= x1`.
- **Un texte obligatoire a au moins un caractère visible** (`CHECK (colonne ~ '\S')`) quand le document le précise : une valeur faite seulement d'espaces est refusée.

## Diagramme

```mermaid
erDiagram
    document ||--o{ lecture : "est lu par"
    lecture ||--o{ page : "découpe en"
    page ||--o{ bloc : "contient"
    bloc ||--o{ ligne : "contient"
    ligne ||--o{ segment : "se découpe en"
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
        boolean active "une seule par document"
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
        integer ordre "ordre de lecture"
        text type_bloc "texte, image, tableau"
        text zone "en_tete, corps, pied"
        double x0
        double y0
        double x1
        double y1
    }
    ligne {
        bigint id PK
        bigint bloc_id FK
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
        integer debut "en caractères, à partir de 0"
        integer fin "non comprise"
        text cible_texte "telle qu'écrite"
        text type_cible "section, annexe, tableau, page, externe"
        bigint section_cible_id FK "facultatif"
        text origine "lien_pdf, numerotation, llm, manuel"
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
- **`producteur` et `createur` aident à vérifier qu'un PDF est natif** (décision 27). Ils disent quel logiciel a fabriqué le fichier : un logiciel de mise en page ou de traitement de texte (InDesign, Word) annonce un PDF natif, un logiciel de numérisation annonce un scan. C'est un indice, affiché dans les messages de refus, jamais une règle : ces champs sont facultatifs et faciles à modifier.
- **`chiffre` dit si le PDF était protégé.** Un PDF protégé contre la copie ou l'impression s'ouvre sans mot de passe et se lit normalement : il est accepté, avec `chiffre = true`. Un PDF qui exige un mot de passe pour s'ouvrir est refusé, et n'entre donc jamais dans la base.
- **Ni auteur, ni titre, ni sujet, ni mots-clés.** Ce sont des textes libres, écrits par l'auteur du fichier : ils n'aident pas à savoir si le PDF est natif, et peuvent contenir le nom d'un assureur ou d'une personne, ce qui irait contre l'anonymisation.

### Table `lecture`

**Rôle.** Une lecture d'un document par un outil. Un document peut avoir plusieurs lectures, par exemple une avec pdfplumber puis une avec Marker. Les tables `page`, `bloc` et les suivantes sont rattachées à une lecture, pas au document : deux outils ne découpent pas un PDF de la même façon, et chaque découpage reste lié à l'outil qui l'a produit.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `document_id` | `bigint` | `1` | Le document lu. |
| `outil` | `text` | `pdfplumber` | L'outil de lecture. |
| `version_outil` | `text` | `0.11.4` | Sa version exacte. |
| `methode` | `text` | `marges-v1` | La méthode qui a découpé les blocs et décidé de leur ordre et de leur zone. |
| `lu_le` | `timestamptz` | `2026-12-02 14:06:12+01` | Date de la lecture. |
| `nb_pages_lues` | `integer` | `48` | Nombre de pages que l'outil a réellement lues. |
| `active` | `boolean` | `true` | La lecture qu'utilise la couche métier. |
| `avec_segments` | `boolean` | `true` | La lecture a produit des segments (mise en forme). |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `document_id` : obligatoire, clé étrangère vers `document(id)`, `ON DELETE RESTRICT`. On ne peut pas supprimer un document qui a des lectures.
- `outil`, `version_outil`, `methode` : obligatoires, avec au moins un caractère visible.
- `lu_le` : obligatoire, vaut par défaut l'heure d'insertion.
- `nb_pages_lues` : obligatoire, positif ou nul.
- `active` : obligatoire, `false` par défaut.
- `avec_segments` : obligatoire, `false` par défaut.
- **Une seule lecture active par document** : index unique partiel `CREATE UNIQUE INDEX lecture_une_active ON lecture (document_id) WHERE active;`.
- **Index sur `document_id`** (`CREATE INDEX lecture_document_id ON lecture (document_id);`), selon la règle générale des clés étrangères (voir « Règles générales »). L'index partiel ci-dessus ne suffit pas : il ne couvre que les lectures actives.
- **Contrôlé par le code d'insertion, pas par la base** (voir « Décisions ») : `nb_pages_lues` ne dépasse pas `document.nb_pages`, et une lecture incomplète n'est jamais active.
- **Contrôlé par le code d'insertion** : si `avec_segments` est vrai, chaque ligne de la lecture a des segments ; s'il est faux, la lecture n'en a aucun. Tout autre cas est une anomalie.

**Raison des choix.**

- **Plusieurs lectures par document** : on peut comparer deux outils sur le même fichier, ou relire avec une nouvelle version, sans perdre l'ancienne lecture.
- **`version_outil` obligatoire** : une nouvelle version d'un outil peut lire autrement. Sans la version, on ne saurait pas expliquer pourquoi deux lectures diffèrent.
- **`methode` à côté de l'outil** : un outil comme pdfplumber donne des caractères et leurs positions, mais ni zone (en-tête, corps, pied) ni ordre de lecture. Ce sont des règles du projet qui les décident. Le nom de la méthode (avec sa version) dit quelles règles ont produit les blocs : si on change de règle, les anciennes lectures restent compréhensibles. `methode` décrit aussi la mise en forme : comment `gras` et `italique` ont été obtenus (par exemple, déduits du nom de la police), et comment la couleur a été convertie en `#RRGGBB`.
- **`avec_segments` explicite** : sans cette colonne, une lecture qui ne produit pas de segments et une lecture dont les segments ont été perdus se ressembleraient. La colonne dit ce qu'on doit trouver, et le code vérifie qu'on le trouve.
- **`nb_pages_lues` à côté de `document.nb_pages`** : si l'outil s'arrête en route, la différence le montre (`nb_pages_lues < nb_pages`). On repère une lecture incomplète sans relire le texte.
- **`active` et l'index unique partiel** : la couche métier doit savoir sans ambiguïté sur quelle lecture elle s'appuie. L'index rend impossible d'avoir deux lectures actives pour un même document. Il permet en revanche zéro lecture active, par exemple pendant qu'on compare deux outils.
- **`ON DELETE RESTRICT` plutôt que `CASCADE`** : supprimer un document ne doit jamais effacer ses lectures, et ce qui en dépend, sans qu'on l'ait voulu.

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
- **Contrôlé par le code d'insertion** : `numero` ne dépasse pas `document.nb_pages`, et le nombre de pages d'une lecture vaut `lecture.nb_pages_lues`.

**Raison des choix.**

- **Le numéro du fichier, pas celui imprimé** : le numéro imprimé en pied de page (« 7/32 ») peut différer, ou manquer. Le numéro du fichier est sans ambiguïté ; le numéro imprimé, s'il sert, sera lu dans un bloc.
- **Les dimensions dans la page** : elles donnent l'échelle des coordonnées des blocs. Une page peut être en paysage au milieu d'un document en portrait.
- **`double precision`** : les dimensions PDF sont rarement entières (595,28).
- **La rotation** : une page peut être enregistrée en portrait et affichée tournée. Sans la rotation, on ne saurait pas dans quel sens lire les coordonnées. **Convention** : `largeur`, `hauteur` et les coordonnées des blocs sont celles de la page telle qu'elle s'affiche, après rotation ; `rotation` garde la trace de ce que le fichier déclarait.
- **Unicité (`lecture_id`, `numero`)** : sans elle, une page lue deux fois par erreur passerait inaperçue.
- **`ON DELETE CASCADE`** : les pages font partie de la lecture ; supprimer une lecture fautive les efface avec elle. La protection viendra des tables métier, qui pointeront vers la couche document avec `RESTRICT` (voir « Décisions »).

### Table `bloc`

**Rôle.** Une zone rectangulaire d'une page, d'un seul type physique : du texte, une image ou un tableau. Le bloc décrit la forme, pas le sens : un bloc de texte n'est ni une garantie ni une exclusion, ce rôle appartient à la couche métier. Le texte d'un bloc `texte` est porté par la table `ligne`, celui d'un bloc `tableau` par la table `cellule`.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `page_id` | `bigint` | `12` | La page qui contient le bloc. |
| `ordre` | `integer` | `3` | Rang du bloc dans l'ordre de lecture de la page, à partir de 1. |
| `type_bloc` | `text` | `texte` | `texte`, `image` ou `tableau`. |
| `zone` | `text` | `corps` | `en_tete`, `corps` ou `pied`. |
| `x0`, `y0` | `double precision` | `56.7`, `102.4` | Coin haut gauche du rectangle, en points PDF. |
| `x1`, `y1` | `double precision` | `538.6`, `180.0` | Coin bas droit du rectangle, en points PDF. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `page_id` : obligatoire, clé étrangère vers `page(id)`, `ON DELETE CASCADE`.
- `ordre` : obligatoire, au moins 1.
- `type_bloc` : obligatoire, `CHECK (type_bloc IN ('texte', 'image', 'tableau'))`.
- `zone` : obligatoire, `CHECK (zone IN ('en_tete', 'corps', 'pied'))`.
- `x0`, `y0`, `x1`, `y1` : obligatoires, positifs ou nuls, avec `x0 <= x1` et `y0 <= y1`.
- **Unique : (`page_id`, `ordre`)**. Deux blocs d'une page n'ont pas le même rang.
- **Contrôlé par le code d'insertion** : le rectangle tient dans la page (`x1 <= largeur`, `y1 <= hauteur`).

**Raison des choix.**

- **Types physiques uniquement** : `texte`, `image`, `tableau` se constatent sans comprendre le contrat. Un titre, une définition ou une exclusion sont des interprétations : elles iront dans la couche métier, qui pourra se tromper sans abîmer la couche document.
- **Le contenu selon le type** : le texte d'un bloc `texte` est dans la table `ligne` ; le contenu d'un bloc `tableau` est dans la table `cellule` ; un bloc `image` n'a pas de contenu enregistré, seulement sa place sur la page.
- **L'ordre de lecture** : sur une page en deux colonnes, l'ordre de haut en bas ne suffit pas. `ordre` garde l'ordre retenu par la lecture.
- **La zone** : séparer l'en-tête et le pied de page du corps évite de mêler « Conditions générales – page 7 » au texte d'une clause. La façon de décider la zone et l'ordre est notée dans `lecture.methode`.
- **Origine en haut à gauche, y vers le bas** : c'est la convention de pdfplumber, et celle de la lecture humaine. Le format PDF lui-même met l'origine en bas à gauche ; la convention est donc écrite ici, pour qu'aucun outil ne l'inverse en silence.
- **`CHECK` plutôt qu'un type énuméré** : ajouter une valeur à un `CHECK` est simple. Modifier un type énuméré PostgreSQL l'est moins.

### Table `ligne`

**Rôle.** Une ligne de texte telle que lue, à l'intérieur d'un bloc. **C'est l'unité qu'on cite** : quand le système justifie une réponse, il renvoie à des lignes, et l'expert peut les retrouver sur la page.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `bloc_id` | `bigint` | `3` | Le bloc qui contient la ligne. |
| `rang` | `integer` | `2` | Rang de la ligne dans son bloc, à partir de 1. |
| `texte` | `text` | `Sont exclus les dommages résul-` | Le texte brut, exactement tel que lu. |
| `x0`, `y0` | `double precision` | `56.7`, `118.2` | Coin haut gauche, en points, sur la page affichée. |
| `x1`, `y1` | `double precision` | `512.3`, `129.8` | Coin bas droit, en points, sur la page affichée. |

**Contraintes.**

- `id` : clé primaire, `GENERATED ALWAYS AS IDENTITY`.
- `bloc_id` : obligatoire, clé étrangère vers `bloc(id)`, `ON DELETE CASCADE`.
- `rang` : obligatoire, au moins 1.
- **Unique : (`bloc_id`, `rang`)**.
- `texte` : obligatoire, avec au moins un caractère visible (`CHECK (texte ~ '\S')`). Une ligne vide n'est pas enregistrée.
- `x0`, `y0`, `x1`, `y1` : obligatoires, positifs ou nuls, `x0 <= x1` et `y0 <= y1`.
- **Contrôlé par le code d'insertion** :
  - les rangs d'un bloc se suivent sans trou (1, 2, 3…) ;
  - la ligne tient dans le rectangle de son bloc ;
  - seul un bloc de type `texte` contient des lignes.

**Raison des choix.**

- **La ligne comme unité de citation** : c'est ce qu'un expert voit et peut pointer du doigt (« page 12, 3e ligne de l'article 4 »). Un mot serait trop petit pour porter un sens ; un bloc, trop gros pour une citation précise.
- **Le texte exactement tel que lu, sans correction** : la citation doit être vérifiable mot pour mot contre le PDF. Les mots coupés en fin de ligne (« résul- / tant ») sont recollés plus tard, dans la couche métier. Si une correction est fausse, la couche document reste juste. Pour la même raison, les ligatures (« ﬁ ») et les espaces sont gardés tels que l'outil les rend.
- **Pas de lignes vides** : elles n'ont rien à citer. L'espace qu'elles occupaient reste visible dans l'écart entre les coordonnées des lignes voisines.
- **Rang sans trou** : « la 3e ligne du bloc » doit toujours désigner la même ligne. Une contrainte `CHECK` ne peut pas vérifier une suite d'enregistrements : c'est le code qui la contrôle.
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
- Si on veut la numérotation de la lecture active seulement, on filtre sur `lecture.active`.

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
  - une ligne n'a des segments que si sa lecture a `avec_segments` vrai, et dans ce cas chaque ligne en a.

**Raison des choix.**

- **Des positions plutôt que le texte recopié** : le texte n'existe qu'à un endroit, `ligne.texte`. Un segment ne peut donc pas contredire sa ligne.
- **Positions en caractères, début compris, fin non comprise** (comme en Python : `texte[debut:fin]`). La longueur d'un segment vaut `fin - debut`. Attention : en SQL, `substr` compte à partir de 1, et le morceau s'écrit `substr(texte, debut + 1, fin - debut)`.
- **Couverture complète** : chaque caractère d'une ligne découpée a une mise en forme connue. Un trou voudrait dire qu'un morceau de la ligne a été perdu.
- **Table facultative** : la mise en forme est un indice utile, mais tous les outils ne la donnent pas. Une lecture sans segments reste complète pour la citation.
- **`gras` et `italique` gardés** : c'est une information fournie par la lecture. Quand l'outil la déduit (du nom de la police, par exemple), la règle est notée dans `lecture.methode`.
- **Couleur facultative, en `#RRGGBB`** : un format unique et lisible, quel que soit le système de couleurs du PDF. Tous les outils ne la donnent pas ; la conversion (depuis le gris, le RVB ou le CMJN) est un choix, noté dans `lecture.methode`.

### Table `cellule`

**Rôle.** Une case d'un tableau, à l'intérieur d'un bloc de type `tableau`. C'est là que se lisent les plafonds, franchises et montants. Une case peut couvrir plusieurs rangées ou colonnes (cases fusionnées). Dans un tableau, la cellule est l'unité qu'on cite, comme la ligne dans le texte.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `bloc_id` | `bigint` | `27` | Le bloc `tableau` qui contient la case. |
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
- `bloc_id` : obligatoire, clé étrangère vers `bloc(id)`, `ON DELETE CASCADE`.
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
- `parent_id` : facultatif, clé étrangère vers `section(id)`, `ON DELETE CASCADE` ; `CHECK (parent_id <> id)`.
- `rang` : obligatoire, au moins 1.
- **Unique : (`lecture_id`, `parent_id`, `rang`), avec `NULLS NOT DISTINCT`**. Sans cette option, PostgreSQL laisserait deux sections de premier niveau prendre le même rang, parce que deux `parent_id` vides ne sont pas considérés comme égaux.
- `numero` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `titre` : obligatoire, avec au moins un caractère visible.
- `page_id` : obligatoire, clé étrangère vers `page(id)`.
- `y` : obligatoire, positif ou nul.
- `ligne_titre_id` : facultatif, clé étrangère vers `ligne(id)`.
- `origine` : obligatoire, `CHECK (origine IN ('signets', 'balises', 'sommaire', 'numerotation', 'typographie', 'mise_en_page', 'modele', 'llm', 'manuel'))`.
- **Contrôlé par le code d'insertion** :
  - le parent, la page et la ligne du titre appartiennent à la même lecture que la section ;
  - la ligne du titre, si elle est remplie, est sur la page `page_id` ;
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
- `numero` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `titre` : obligatoire, avec au moins un caractère visible.
- `page_annoncee` : facultative ; si elle est remplie, avec au moins un caractère visible.
- `ligne_id` : obligatoire, clé étrangère vers `ligne(id)`.
- `section_id` : facultatif, clé étrangère vers `section(id)`, `ON DELETE SET NULL` ; **unique quand il est rempli** (une contrainte `UNIQUE` ordinaire, qui laisse passer plusieurs valeurs vides).
- **Contrôlé par le code d'insertion** :
  - la ligne et la section appartiennent à la même lecture que l'entrée ;
  - les rangs se suivent sans trou, dans l'ordre des lignes.

**Raison des choix.**

- **Le sommaire gardé à part du plan** : le plan est reconstruit, le sommaire est annoncé. Les garder séparés permet de les comparer. Les fondre en une seule table effacerait les désaccords qu'on cherche justement à voir.
- **`page_annoncee` en texte, tel quel** : le numéro imprimé peut différer du numéro réel de la page dans le fichier (couverture non numérotée, pages en chiffres romains, « A-3 »). Le comparer à la page réelle est un contrôle, pas une correction. Elle est facultative, car certaines entrées (un titre de partie, par exemple) n'ont pas de numéro de page.
- **Sans les points de conduite** : ils ne font pas partie du titre, et gêneraient la comparaison avec `section.titre`. Le texte exact, points compris, reste dans `ligne.texte`.
- **Une entrée au plus par section** : sinon la vue `table_des_matieres` afficherait une section deux fois.
- **Le niveau n'est pas stocké** : il se déduit du numéro (`2.4` est sous `2`) ou de la position (le retrait de la ligne, `ligne.x0`).
- **`ON DELETE SET NULL` sur `section_id`** : si on reconstruit le plan, l'entrée du sommaire reste, simplement non rattachée. Le sommaire ne dépend pas du plan.

### Table `renvoi`

**Rôle.** Un endroit du texte qui renvoie explicitement ailleurs, en nommant sa cible : « voir article 4 », « annexe 1 », « article L113-1 du Code des assurances ». Les renvois de sens (« tel que défini ci-dessus », « les biens mentionnés plus haut ») n'en font pas partie : les comprendre demande une interprétation, qui relève de la couche métier.

| Colonne | Type SQL | Exemple | Description |
|---|---|---|---|
| `id` | `bigint`, généré automatiquement | `1` | Clé numérique. |
| `ligne_id` | `bigint` | `231` | La ligne où commence le renvoi. |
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
- `ligne_id` : obligatoire, clé étrangère vers `ligne(id)`, `ON DELETE CASCADE`.
- `debut` : obligatoire, positif ou nul ; `fin` : obligatoire, `fin > debut`.
- **Unique : (`ligne_id`, `debut`)**.
- `cible_texte` : obligatoire, avec au moins un caractère visible.
- `type_cible` : obligatoire, `CHECK (type_cible IN ('section', 'annexe', 'tableau', 'page', 'externe'))`.
- `section_cible_id` : facultatif, clé étrangère vers `section(id)`, `ON DELETE SET NULL`.
- **Seuls les renvois vers une section ou une annexe peuvent viser une section du document** : `CHECK (section_cible_id IS NULL OR type_cible IN ('section', 'annexe'))`.
- `origine` : obligatoire, `CHECK (origine IN ('lien_pdf', 'numerotation', 'llm', 'manuel'))`.
- **Contrôlé par le code d'insertion** :
  - `fin` ne dépasse pas la longueur de `ligne.texte` ;
  - pour un renvoi sur une seule ligne, `texte[debut:fin]` vaut exactement `cible_texte` ;
  - pour un renvoi sur deux lignes, `fin` est la fin de la première ligne, et `cible_texte` garde la cible entière ;
  - la section visée appartient à la même lecture que la ligne.

**Raison des choix.**

- **Ancré sur une ligne, par position** : comme les segments, le renvoi ne recopie pas le texte de la ligne. On le retrouve à l'endroit exact où il est imprimé, et on peut le citer. Un renvoi sur deux lignes (« l'ar- / ticle 4 ») est ancré sur la première.
- **La cible seule, pas l'expression** : « voir », « prévues à », « conformément à » varient sans changer la cible. Repérer la cible seule permet de vérifier, sur une ligne, que la position et `cible_texte` disent la même chose.
- **`cible_texte` gardée telle qu'écrite** : même quand on retrouve la section visée, le texte d'origine reste. On peut toujours vérifier que le rattachement est juste.
- **`type_cible`** : distingue ce qu'on peut chercher dans ce PDF (section, annexe, tableau, page) de ce qui est ailleurs (`externe`). Les renvois externes, au Code des assurances ou aux conditions particulières, gardent seulement leur texte : leur cible n'est pas dans ce document.
- **Une annexe peut viser une section** : une annexe figure souvent dans le plan comme une section. Les cibles `tableau` et `page` ne sont pas rattachées pour l'instant (voir « Questions ouvertes »).
- **Seulement les renvois explicites** : un renvoi qui nomme sa cible se reconnaît sans interpréter. « Tel que défini ci-dessus » demande de comprendre le texte : c'est le travail de la couche métier.
- **`ON DELETE SET NULL` sur `section_cible_id`** : si on reconstruit le plan, le renvoi reste, simplement non rattaché.
- **`origine`** : un lien du PDF est posé par l'auteur, un `llm` interprète. Comme pour les sections, on peut relire en priorité les renvois les moins sûrs.

### Vue `table_des_matieres`

**Rôle.** Le plan de chaque document, prêt à lire : une ligne par section de la **lecture active** de chaque document, avec son niveau, son chemin dans le plan, ses pages de début et de fin, et la page annoncée par le sommaire.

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
JOIN lecture  l ON l.id = s.lecture_id AND l.active
JOIN document d ON d.id = l.document_id
JOIN arbre    a ON a.id = s.id
JOIN ordonne  o ON o.id = s.id
LEFT JOIN entree_sommaire e ON e.section_id = s.id;
```

**Comment les colonnes calculées sont obtenues.**

- **`niveau`** : 1 pour une section sans parent, puis le niveau du parent plus un, en descendant l'arbre.
- **`chemin_numeros`, `chemin_titres`** : les numéros (ou titres) des ancêtres puis de la section, séparés par « › » (« 2 › 2.4 › 2.4-c »). Une section sans numéro est sautée dans `chemin_numeros`, parce que `array_to_string` ignore les valeurs vides.
- **`ordre`** : la place de la section dans le document, en lisant les titres de page en page, de haut en bas. Si deux titres sont à la même hauteur, le parent passe avant l'enfant.
- **`page_fin`** : la page où commence la section suivante **de même niveau ou de niveau supérieur**. Les sous-sections font donc partie de leur section : l'article 2.4 s'étend sur 2.4-a, 2.4-b, 2.4-c. Pour la dernière section, c'est la dernière page lue.
- **`page_annoncee`** : vient de l'entrée du sommaire rattachée à la section, s'il y en a une.

**À savoir.** `page_fin` est la page où **commence** la section suivante, sans correction. Si celle-ci commence tout en haut d'une page, la section courante a en fait fini à la page d'avant. La vue ne le corrige pas : il faudrait un seuil arbitraire (« moins de 10 % de la hauteur »), et elle ne lit pas les lignes. C'est un choix de simplicité.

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

**Les commandes.**

| Commande | Effet |
|---|---|
| `uv run couverture pg` | Vérifie la connexion, la version de PostgreSQL et celle de pgvector. N'écrit rien. |
| `uv run couverture pg --etat` | Liste les migrations appliquées (avec leur date), celles en attente, et les problèmes. N'écrit rien : si la table de suivi manque, il le dit et compte toutes les migrations en attente. |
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

**Les tests.** Ceux qui ont besoin de PostgreSQL tournent dans une base jetable, `couverture_test_<aléatoire>`, créée pour chaque test puis supprimée, même en cas d'échec. Le code refuse de tester sur une base qui ne porte pas ce préfixe, et en particulier sur `couverture`. Ces tests sont sautés si le serveur ne répond pas, si le mot de passe manque ou si l'utilisateur n'a pas le droit de créer une base.

## Inspirations

La décomposition du document en tables relationnelles, et l'ancrage des sections par page et par position, s'inspirent de la série « Enterprise Document Intelligence » de K. Shi et A. Shi (Towards Data Science). Ce schéma s'en écarte sur quatre points :

- **Le document et sa lecture sont séparés** : un même PDF peut être lu par plusieurs outils, et tout ce qui est extrait (pages, blocs, lignes, plan) est rattaché à une lecture, pas au fichier. On peut comparer deux lectures sans rien perdre.
- **Une table `bloc`** entre la page et la ligne : elle donne le type physique (texte, image, tableau), la zone (en-tête, corps, pied) et l'ordre de lecture, sans rien interpréter.
- **Un plan sans redondance, avec son origine** : le niveau et la fin des sections ne sont pas stockés mais calculés à partir de l'arbre, et chaque section dit quelle source l'a fait reconnaître.
- **Le sommaire imprimé sert de contrôle** : il est gardé à part du plan reconstruit, pour que leurs désaccords restent visibles.

## Décisions

1. **`nb_pages_lues` ≤ `document.nb_pages`** : contrôlé par le code d'insertion. Une contrainte `CHECK` ne peut pas comparer deux tables ; un déclencheur (trigger) le pourrait, mais ajouterait une logique cachée dans la base. À revoir si d'autres outils que le code écrivent dans la base.
2. **Une lecture incomplète n'est jamais active** (`nb_pages_lues < nb_pages` interdit avec `active = true`) : contrôlé par le code, pour la même raison.
3. **Relire avec le même outil et la même version est permis** : pas de contrainte unique sur (`document_id`, `outil`, `version_outil`) ; `lu_le` distingue les lectures.
4. **Suppression** : `RESTRICT` entre `document` et `lecture` ; `CASCADE` de `lecture` vers `page` et de `page` vers `bloc`, car pages et blocs font partie d'une lecture. Les tables métier pointeront vers la couche document avec `RESTRICT`, pour qu'on ne puisse pas supprimer une lecture dont la couche métier se sert.
5. **Contenu des blocs** : le texte dans la table `ligne` ; les cases de tableau dans la table `cellule` ; rien pour les images.
6. **`lecture.methode`** : la règle qui décide du découpage en blocs, de leur ordre et de leur zone est notée pour chaque lecture.
7. **`page.rotation`** : gardée pour chaque page ; les dimensions et les coordonnées sont celles de la page affichée.
8. **La ligne est l'unité de citation** ; son texte est gardé tel que lu, et toute correction (mots coupés recollés…) se fait dans la couche métier.
9. **On ne stocke pas ce qu'on peut calculer** : le numéro de ligne dans la page vient de la vue `ligne_numerotee`, qui ne numérote que le corps.
10. **Lignes vides non enregistrées** ; rangs sans trou, contrôlés par le code.
11. **Seuls les blocs `texte` ont des lignes.**
12. **Segments facultatifs, signalés par `lecture.avec_segments`** ; si elle est vraie, chaque ligne de la lecture a des segments ; repérés par position dans le texte de la ligne, sans recopier le texte ; sans chevauchement et couvrant toute la ligne.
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
24. **Les textes ont au moins un caractère visible** (`nom_fichier`, `outil`, `version_outil`, `methode`, `segment.police`, et `section.numero`, `entree_sommaire.numero` et `entree_sommaire.page_annoncee` quand ils sont remplis) : une valeur faite seulement d'espaces est refusée.
25. **Les coordonnées, dimensions et tailles sont des nombres finis** (ni `NaN` ni `Infinity`), dans toutes les colonnes `double precision` (voir « Règles générales »).
26. **Le chemin du fichier sur le disque n'est pas stocké.** C'est l'empreinte, pas l'emplacement, qui identifie le document ; un même fichier peut se trouver à plusieurs endroits, ou être déplacé. Seul `nom_fichier` est gardé, à titre de renseignement.
27. **PDF natifs seulement.** Un PDF scanné est refusé, même s'il a une couche de texte invisible ajoutée par une reconnaissance de caractères : son texte n'est pas celui du contrat, mais ce qu'un logiciel a cru y lire, et une citation « mot pour mot » n'aurait plus de sens. Le contrôle est fait sur la lecture, avant tout enregistrement (une anomalie refuse toute la lecture) :

    | Cas | Effet |
    |---|---|
    | Le PDF exige un mot de passe pour s'ouvrir | refusé |
    | Une page porte du texte invisible (mode de rendu « invisible », celui qu'ajoute une reconnaissance de caractères) | refusé : « page 3 : texte invisible, PDF scanné ? » |
    | Une image couvre la page (au moins 90 % de sa surface) et aucun texte n'y est lisible | refusé : « page 3 : une image couvre la page et aucun texte n'est lisible, PDF scanné ? » |
    | Une page sans texte ni image pleine page (page blanche, couverture dessinée) | accepté, signalé |
    | Une image pleine page avec du texte lisible (image de fond) | accepté, signalé |
    | Un PDF protégé contre la copie, qui s'ouvre sans mot de passe | accepté, avec `chiffre = true` |

    Les règles sont choisies pour ne refuser aucun PDF natif : sur nos quatre conditions générales, toutes natives, « une page sans texte » aurait refusé deux d'entre elles (couverture, pages blanches), et « une image pleine page » une (images de fond sous le texte). Le producteur et le créateur figurent dans les messages comme indice, jamais comme règle. Les cas signalés sont affichés par la commande, pas enregistrés : ils se retrouvent à partir de la base (une page sans ligne ni cellule ; un bloc `image` qui couvre la page), à condition que le lecteur enregistre chaque image comme un bloc `image`.

## Questions ouvertes

- **Un tableau coupé sur deux pages** forme deux blocs `tableau`, un par page : comment les relier (même tableau, rangées qui se suivent, en-têtes répétés ou non).
- **Les renvois vers un tableau ou une page** ne sont pas rattachés à leur cible : il n'y a ni `bloc_cible_id` ni `page_cible_id`. Seul `cible_texte` est gardé. À revoir si la couche métier en a besoin.
