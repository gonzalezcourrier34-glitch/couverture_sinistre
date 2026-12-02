-- 003 : tables ligne et segment, vue ligne_numerotee
-- (bdd/SCHEMA.md, « Table `ligne` », « Vue `ligne_numerotee` » et « Table `segment` »).
-- Règle générale : coordonnées et tailles sont des nombres finis (`< 'Infinity'` écarte aussi NaN).
-- Contrôlés par le code d'insertion, pas ici : rangs d'un bloc sans trou ; la ligne tient dans son bloc ; seul un
-- bloc `texte` a des lignes ; segments sans chevauchement, couvrant toute la ligne (fin <= longueur du texte) ;
-- segments présents si et seulement si lecture.avec_segments.

CREATE TABLE ligne (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    bloc_id bigint NOT NULL REFERENCES bloc (id) ON DELETE CASCADE,
    rang    integer NOT NULL CHECK (rang >= 1),
    texte   text NOT NULL CHECK (texte ~ '\S'),     -- tel que lu ; une ligne vide n'est pas enregistrée
    x0      double precision NOT NULL CHECK (x0 >= 0 AND x0 < 'Infinity'),
    y0      double precision NOT NULL CHECK (y0 >= 0 AND y0 < 'Infinity'),
    x1      double precision NOT NULL CHECK (x1 >= 0 AND x1 < 'Infinity'),
    y1      double precision NOT NULL CHECK (y1 >= 0 AND y1 < 'Infinity'),
    CHECK (x0 <= x1),
    CHECK (y0 <= y1),
    UNIQUE (bloc_id, rang)                  -- indexe aussi la clé étrangère bloc_id
);

-- Positions en caractères dans ligne.texte : début compris, fin non comprise (texte[debut:fin] en Python).
CREATE TABLE segment (
    id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ligne_id bigint NOT NULL REFERENCES ligne (id) ON DELETE CASCADE,
    debut    integer NOT NULL CHECK (debut >= 0),
    fin      integer NOT NULL,
    police   text NOT NULL CHECK (police ~ '\S'),
    taille   double precision NOT NULL CHECK (taille > 0 AND taille < 'Infinity'),
    gras     boolean NOT NULL,
    italique boolean NOT NULL,
    couleur  char(7) CHECK (couleur ~ '^#[0-9A-F]{6}$'),   -- facultative : NULL si l'outil ne la donne pas
    CHECK (fin > debut),
    UNIQUE (ligne_id, debut)                -- indexe aussi la clé étrangère ligne_id
);

-- Numéro de chaque ligne du corps dans sa page, calculé (jamais stocké) : ordre des blocs, puis rang dans le bloc.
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
