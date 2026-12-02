-- 004 : tables section et entree_sommaire, vue table_des_matieres
-- (bdd/SCHEMA.md, « Table `section` », « Table `entree_sommaire` » et « Vue `table_des_matieres` »).
-- Ni le niveau ni la fin d'une section ne sont stockés : la vue les calcule.
-- Contrôlés par le code d'insertion, pas ici : parent, page et lignes de la même lecture que la section ou
-- l'entrée ; ligne du titre sur la page page_id ; y <= hauteur de la page ; pas de boucle dans le plan ; rangs
-- sans trou, dans l'ordre (page, y) des titres ou dans l'ordre des lignes du sommaire.

CREATE TABLE section (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lecture_id     bigint NOT NULL REFERENCES lecture (id) ON DELETE CASCADE,
    parent_id      bigint REFERENCES section (id) ON DELETE CASCADE,   -- vide au premier niveau
    rang           integer NOT NULL CHECK (rang >= 1),
    numero         text CHECK (numero ~ '\S'),                          -- tel qu'imprimé, facultatif
    titre          text NOT NULL CHECK (titre ~ '\S'),                  -- tel qu'imprimé
    page_id        bigint NOT NULL REFERENCES page (id),                -- NO ACTION
    y              double precision NOT NULL CHECK (y >= 0 AND y < 'Infinity'),   -- haut du titre
    ligne_titre_id bigint REFERENCES ligne (id),                        -- NO ACTION, facultatif
    origine        text NOT NULL CHECK (origine IN ('signets', 'balises', 'sommaire', 'numerotation', 'typographie',
                                                    'mise_en_page', 'modele', 'llm', 'manuel')),
    CHECK (parent_id <> id),
    -- Deux sections de premier niveau (parent_id vide) ne peuvent pas avoir le même rang ; indexe aussi lecture_id.
    UNIQUE NULLS NOT DISTINCT (lecture_id, parent_id, rang)
);

-- Règle générale : chaque clé étrangère est indexée (lecture_id l'est par l'unicité ci-dessus).
CREATE INDEX section_parent_id ON section (parent_id);
CREATE INDEX section_page_id ON section (page_id);
CREATE INDEX section_ligne_titre_id ON section (ligne_titre_id);

CREATE TABLE entree_sommaire (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lecture_id    bigint NOT NULL REFERENCES lecture (id) ON DELETE CASCADE,
    rang          integer NOT NULL CHECK (rang >= 1),
    numero        text CHECK (numero ~ '\S'),                  -- tel qu'imprimé, facultatif
    titre         text NOT NULL CHECK (titre ~ '\S'),          -- sans les points de conduite
    page_annoncee text CHECK (page_annoncee ~ '\S'),           -- tel qu'imprimé, facultatif
    ligne_id      bigint NOT NULL REFERENCES ligne (id),       -- NO ACTION ; la première ligne de l'entrée
    section_id    bigint UNIQUE REFERENCES section (id) ON DELETE SET NULL,   -- une entrée au plus par section
    UNIQUE (lecture_id, rang)                                  -- indexe aussi lecture_id
);

-- Règle générale : chaque clé étrangère est indexée (section_id l'est par son unicité).
CREATE INDEX entree_sommaire_ligne_id ON entree_sommaire (ligne_id);

-- Le plan de la lecture active de chaque document, avec niveau, chemins, pages de début et de fin.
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
