-- 005 : tables cellule et renvoi (bdd/SCHEMA.md, « Table `cellule` » et « Table `renvoi` »).
-- Règle générale : coordonnées finies (`< 'Infinity'` écarte aussi NaN) ; chaque clé étrangère est indexée.
-- Contrôlés par le code d'insertion, pas ici :
--   cellule : seul un bloc `tableau` a des cellules ; une case fusionnée est enregistrée une fois (en haut à gauche) ;
--             grille sans trou ni recouvrement ; la case tient dans son bloc ;
--   renvoi  : fin <= longueur de ligne.texte ; sur une ligne, texte[debut:fin] = cible_texte ; sur deux lignes, fin
--             est la fin de la première ; la section visée est de la même lecture que la ligne.

CREATE TABLE cellule (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    bloc_id         bigint NOT NULL REFERENCES bloc (id) ON DELETE CASCADE,
    rangee          integer NOT NULL CHECK (rangee >= 1),
    colonne         integer NOT NULL CHECK (colonne >= 1),
    fusion_rangees  integer NOT NULL DEFAULT 1 CHECK (fusion_rangees >= 1),
    fusion_colonnes integer NOT NULL DEFAULT 1 CHECK (fusion_colonnes >= 1),
    entete          boolean NOT NULL DEFAULT false,
    texte           text NOT NULL,          -- brut, avec ses retours à la ligne ; vide pour une case vide
    x0              double precision NOT NULL CHECK (x0 >= 0 AND x0 < 'Infinity'),
    y0              double precision NOT NULL CHECK (y0 >= 0 AND y0 < 'Infinity'),
    x1              double precision NOT NULL CHECK (x1 >= 0 AND x1 < 'Infinity'),
    y1              double precision NOT NULL CHECK (y1 >= 0 AND y1 < 'Infinity'),
    CHECK (x0 <= x1),
    CHECK (y0 <= y1),
    UNIQUE (bloc_id, rangee, colonne)       -- indexe aussi la clé étrangère bloc_id
);

-- Positions de la cible dans ligne.texte : début compris, fin non comprise (texte[debut:fin] en Python).
CREATE TABLE renvoi (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ligne_id         bigint NOT NULL REFERENCES ligne (id) ON DELETE CASCADE,   -- la ligne où il commence
    debut            integer NOT NULL CHECK (debut >= 0),
    fin              integer NOT NULL,
    cible_texte      text NOT NULL CHECK (cible_texte ~ '\S'),                  -- telle qu'écrite, en entier
    type_cible       text NOT NULL CHECK (type_cible IN ('section', 'annexe', 'tableau', 'page', 'externe')),
    section_cible_id bigint REFERENCES section (id) ON DELETE SET NULL,         -- facultatif
    origine          text NOT NULL CHECK (origine IN ('lien_pdf', 'numerotation', 'llm', 'manuel')),
    CHECK (fin > debut),
    -- Seuls les renvois vers une section ou une annexe peuvent viser une section du document.
    CHECK (section_cible_id IS NULL OR type_cible IN ('section', 'annexe')),
    UNIQUE (ligne_id, debut)                -- indexe aussi la clé étrangère ligne_id
);

CREATE INDEX renvoi_section_cible_id ON renvoi (section_cible_id);
