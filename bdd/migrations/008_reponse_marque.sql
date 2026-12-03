-- 008 : réponses des outils de reconnaissance, marques du Markdown, vue mise_en_forme ;
-- bloc : la réponse dont un bloc reconnu est tiré (bdd/SCHEMA.md, décisions 29 et 30).

-- Chaque appel à un outil de reconnaissance, réussi ou non, avec sa réponse telle que reçue.
-- contenu est la réponse entière, jamais le seul texte : une page blanche reconnue a un contenu
-- (un JSON sans bloc) et un markdown vide ; c'est une réussite.
CREATE TABLE reponse_outil (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id     bigint NOT NULL REFERENCES document (id) ON DELETE RESTRICT,
    numero_page     integer NOT NULL CHECK (numero_page >= 1),
    outil           text NOT NULL CHECK (outil ~ '\S'),
    version_outil   text NOT NULL CHECK (version_outil ~ '\S'),
    reglages        jsonb NOT NULL CHECK (jsonb_typeof(reglages) = 'object')
                                   CHECK (reglages = jsonb_strip_nulls(reglages)),
    materiel        text NOT NULL CHECK (materiel IN ('cpu', 'gpu', 'api')),
    empreinte_image char(64) NOT NULL CHECK (empreinte_image ~ '^[0-9a-f]{64}$'),
    contenu         text CHECK (contenu ~ '\S'),
    markdown        text,                                      -- peut être vide : page blanche
    erreur          text CHECK (erreur ~ '\S'),
    doublon_de      bigint REFERENCES reponse_outil (id),      -- la réponse retenue pour le même appel
    duree_ms        integer NOT NULL CHECK (duree_ms >= 0),
    prix            numeric NOT NULL CHECK (prix >= 0 AND prix < 'Infinity'),
    pages_facturees integer CHECK (pages_facturees >= 0),
    empreinte       char(64) CHECK (empreinte ~ '^[0-9a-f]{64}$'),
    recue_le        timestamptz NOT NULL DEFAULT now(),
    -- Une réponse ou une erreur, jamais les deux.
    CONSTRAINT reponse_outil_reponse_ou_erreur CHECK ((contenu IS NULL) <> (erreur IS NULL)),
    -- Un Markdown seulement avec une réponse.
    CONSTRAINT reponse_outil_markdown_avec_contenu CHECK (markdown IS NULL OR contenu IS NOT NULL),
    -- L'empreinte va avec le contenu.
    CONSTRAINT reponse_outil_empreinte_avec_contenu CHECK ((empreinte IS NULL) = (contenu IS NULL)),
    -- Un doublon est une réussite payée deux fois, gardée avec son contenu et son prix ; jamais lui-même.
    CONSTRAINT reponse_outil_doublon_reussi CHECK (doublon_de IS NULL OR contenu IS NOT NULL),
    CONSTRAINT reponse_outil_doublon_d_une_autre CHECK (doublon_de <> id)
);
-- Le verrou « ne jamais payer deux fois » : une seule réponse retenue par appel. Les échecs et les doublons
-- n'y sont pas soumis.
CREATE UNIQUE INDEX reponse_outil_une_reussie ON reponse_outil
    (document_id, numero_page, empreinte_image, outil, version_outil, reglages)
    WHERE erreur IS NULL AND doublon_de IS NULL;
CREATE INDEX reponse_outil_document_id ON reponse_outil (document_id);
CREATE INDEX reponse_outil_doublon_de ON reponse_outil (doublon_de);

-- Les titres, gras, italiques et listes du Markdown, repérés sur les lignes d'un bloc reconnu.
CREATE TABLE marque (
    id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ligne_id bigint NOT NULL REFERENCES ligne (id) ON DELETE CASCADE,
    debut    integer NOT NULL CHECK (debut >= 0),
    fin      integer NOT NULL,
    nature   text NOT NULL CHECK (nature IN ('titre', 'gras', 'italique', 'liste')),
    niveau   integer CHECK (niveau BETWEEN 1 AND 6),
    CONSTRAINT marque_fin_apres_debut CHECK (fin > debut),
    -- Un niveau pour un titre, et seulement pour lui.
    CONSTRAINT marque_niveau_du_titre CHECK ((nature = 'titre') = (niveau IS NOT NULL)),
    UNIQUE (ligne_id, nature, debut)
);

-- Un bloc reconnu dit de quelle réponse il est tiré, et lui seul. Les blocs déjà enregistrés sont natifs
-- ou des images, sans réponse : la contrainte les accepte tels quels.
ALTER TABLE bloc
    ADD COLUMN reponse_outil_id bigint REFERENCES reponse_outil (id),
    ADD CONSTRAINT bloc_reconnu_a_sa_reponse
        CHECK ((source_texte IS NOT DISTINCT FROM 'reconnu') = (reponse_outil_id IS NOT NULL));
CREATE INDEX bloc_reponse_outil_id ON bloc (reponse_outil_id);

-- La mise en forme du texte natif (segment) et du texte reconnu (marque), réunies pour la lecture.
-- NULL veut dire « pas d'indication », false veut dire « non ».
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
