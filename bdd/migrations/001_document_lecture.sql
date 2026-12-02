-- 001 : tables document et lecture (bdd/SCHEMA.md, « Table `document` » et « Table `lecture` »).
-- Contrôlés par le code d'insertion, pas ici : nb_pages_lues <= document.nb_pages ; une lecture incomplète
-- n'est jamais active ; avec_segments cohérent avec les segments (voir SCHEMA.md, « Décisions »).

CREATE TABLE document (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empreinte     char(64) NOT NULL UNIQUE CHECK (empreinte ~ '^[0-9a-f]{64}$'),
    nom_fichier   text NOT NULL CHECK (nom_fichier ~ '\S'),
    taille_octets bigint NOT NULL CHECK (taille_octets > 0),
    nb_pages      integer NOT NULL CHECK (nb_pages > 0),
    ajoute_le     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE lecture (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id   bigint NOT NULL REFERENCES document (id) ON DELETE RESTRICT,
    outil         text NOT NULL CHECK (outil ~ '\S'),
    version_outil text NOT NULL CHECK (version_outil ~ '\S'),
    methode       text NOT NULL CHECK (methode ~ '\S'),
    lu_le         timestamptz NOT NULL DEFAULT now(),
    nb_pages_lues integer NOT NULL CHECK (nb_pages_lues >= 0),
    active        boolean NOT NULL DEFAULT false,
    avec_segments boolean NOT NULL DEFAULT false
);

-- Une seule lecture active par document (zéro est permis).
CREATE UNIQUE INDEX lecture_une_active ON lecture (document_id) WHERE active;

-- Règle générale : chaque clé étrangère est indexée (l'index partiel ci-dessus ne couvre que les lectures actives).
CREATE INDEX lecture_document_id ON lecture (document_id);
