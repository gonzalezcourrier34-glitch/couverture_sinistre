-- 002 : tables page et bloc (bdd/SCHEMA.md, « Table `page` » et « Table `bloc` »).
-- Coordonnées en points PDF, sur la page affichée (après rotation), origine en haut à gauche, y vers le bas.
-- Règle générale : dimensions et coordonnées sont des nombres finis (`< 'Infinity'` écarte aussi NaN).
-- Contrôlés par le code d'insertion, pas ici : numero <= document.nb_pages ; nombre de pages = nb_pages_lues ;
-- le rectangle d'un bloc tient dans sa page (x1 <= largeur, y1 <= hauteur).

CREATE TABLE page (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lecture_id bigint NOT NULL REFERENCES lecture (id) ON DELETE CASCADE,
    numero     integer NOT NULL CHECK (numero >= 1),
    largeur    double precision NOT NULL CHECK (largeur > 0 AND largeur < 'Infinity'),
    hauteur    double precision NOT NULL CHECK (hauteur > 0 AND hauteur < 'Infinity'),
    rotation   integer NOT NULL DEFAULT 0 CHECK (rotation IN (0, 90, 180, 270)),
    UNIQUE (lecture_id, numero)              -- indexe aussi la clé étrangère lecture_id
);

CREATE TABLE bloc (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    page_id   bigint NOT NULL REFERENCES page (id) ON DELETE CASCADE,
    ordre     integer NOT NULL CHECK (ordre >= 1),
    type_bloc text NOT NULL CHECK (type_bloc IN ('texte', 'image', 'tableau')),
    zone      text NOT NULL CHECK (zone IN ('en_tete', 'corps', 'pied')),
    x0        double precision NOT NULL CHECK (x0 >= 0 AND x0 < 'Infinity'),
    y0        double precision NOT NULL CHECK (y0 >= 0 AND y0 < 'Infinity'),
    x1        double precision NOT NULL CHECK (x1 >= 0 AND x1 < 'Infinity'),
    y1        double precision NOT NULL CHECK (y1 >= 0 AND y1 < 'Infinity'),
    CHECK (x0 <= x1),
    CHECK (y0 <= y1),
    UNIQUE (page_id, ordre)                  -- indexe aussi la clé étrangère page_id
);
