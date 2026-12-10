-- 009 : une lecture ne change plus ; journal des activations ; contrôles, rattachements corrigés, relecture
-- (bdd/SCHEMA.md : « Table `lecture` », « Table `bloc` », « Table `entree_sommaire` », « Table `renvoi` »,
-- « Vue `table_des_matieres` », « Une lecture ne change plus », « Table `controle_document` », « Table `rattachement` »,
-- « Vue `rattachement_retenu` », « Table `activation` », « Vue `lecture_retenue` », « Table `relecture` » ;
-- décisions 31 à 37).
-- Contrôlés par le code d'insertion, pas ici :
--   activation         : une lecture incomplète n'est jamais inscrite (décision 2) ;
--   controle_document  : la cible appartient à la lecture ; le contrôle figure dans lecture.methode (sauf `manuel`) ;
--   rattachement       : la section est de la même lecture que l'élément ; pour un renvoi, seulement si type_cible
--                        est `section` ou `annexe` ; une section reste annoncée par une entrée au plus, après
--                        correction.
-- Ordre : les données existantes sont complétées d'abord, les déclencheurs posés en dernier.

-- 1. bloc : la branche de la règle d'aiguillage qui a décidé du type du bloc (décision 33).
ALTER TABLE bloc ADD COLUMN regle_aiguillage text CHECK (regle_aiguillage ~ '\S');
-- Les blocs déjà enregistrés ont été découpés avant que la règle existe.
UPDATE bloc SET regle_aiguillage = 'avant-aiguillage';
ALTER TABLE bloc ALTER COLUMN regle_aiguillage SET NOT NULL;

-- 2. Le journal des activations remplace lecture.active (décision 32).
-- Le journal vérifie qu'une lecture inscrite est une lecture de son document : clé sur le couple (id, document_id).
ALTER TABLE lecture ADD UNIQUE (id, document_id);

CREATE TABLE activation (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,                -- donne l'ordre du journal
    document_id bigint NOT NULL REFERENCES document (id) ON DELETE RESTRICT,
    lecture_id  bigint REFERENCES lecture (id) ON DELETE RESTRICT,              -- vide : aucune lecture retenue
    raison      text NOT NULL CHECK (raison ~ '\S'),
    decide_par  text NOT NULL CHECK (decide_par ~ '\S'),
    fait_le     timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (lecture_id, document_id) REFERENCES lecture (id, document_id) ON DELETE RESTRICT
);
CREATE INDEX activation_document_id ON activation (document_id);
CREATE INDEX activation_lecture_id ON activation (lecture_id);

-- Chaque lecture active jusqu'ici reçoit sa première inscription.
INSERT INTO activation (document_id, lecture_id, raison, decide_par)
SELECT document_id, id, 'reprise de lecture.active (migration 009)', 'migration 009'
FROM lecture WHERE active ORDER BY id;

-- La lecture retenue de chaque document : celle de sa dernière inscription, si elle n'est pas vide.
CREATE VIEW lecture_retenue AS
SELECT document_id, lecture_id
FROM (SELECT DISTINCT ON (document_id) document_id, lecture_id
      FROM activation
      ORDER BY document_id, id DESC) derniere
WHERE lecture_id IS NOT NULL;

-- 3. Les rattachements d'origine ne changent plus : plus de SET NULL, qui les modifierait (décision 31).
-- Vérifiées en fin de transaction (DEFERRABLE INITIALLY DEFERRED) : quand une lecture est supprimée, ses sections
-- partent dès le premier niveau de la cascade, ses renvois seulement au quatrième (lecture → page → bloc → ligne →
-- renvoi). Vérifiée tout de suite, la clé refuserait la suppression de la lecture entière.
ALTER TABLE entree_sommaire DROP CONSTRAINT entree_sommaire_section_id_fkey,
    ADD CONSTRAINT entree_sommaire_section_id_fkey FOREIGN KEY (section_id) REFERENCES section (id)
        DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE renvoi DROP CONSTRAINT renvoi_section_cible_id_fkey,
    ADD CONSTRAINT renvoi_section_cible_id_fkey FOREIGN KEY (section_cible_id) REFERENCES section (id)
        DEFERRABLE INITIALLY DEFERRED;

-- 4. Les corrections de rattachement s'ajoutent ; la dernière fait foi.
CREATE TABLE rattachement (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,         -- donne l'ordre des corrections
    entree_sommaire_id bigint REFERENCES entree_sommaire (id) ON DELETE CASCADE,
    renvoi_id          bigint REFERENCES renvoi (id) ON DELETE CASCADE,
    section_id         bigint REFERENCES section (id) DEFERRABLE INITIALLY DEFERRED,   -- vide : retiré
    raison             text NOT NULL CHECK (raison ~ '\S'),
    decide_par         text NOT NULL CHECK (decide_par ~ '\S'),
    fait_le            timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT rattachement_un_element CHECK (num_nonnulls(entree_sommaire_id, renvoi_id) = 1)
);
CREATE INDEX rattachement_entree_sommaire_id ON rattachement (entree_sommaire_id);
CREATE INDEX rattachement_renvoi_id ON rattachement (renvoi_id);
CREATE INDEX rattachement_section_id ON rattachement (section_id);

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

-- 5. La vue du plan suit la lecture retenue et le rattachement qui fait foi ; lecture.active peut alors partir.
DROP VIEW table_des_matieres;
DROP INDEX lecture_une_active;
ALTER TABLE lecture DROP COLUMN active;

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

-- 6. Les signaux des contrôles de la couche document (décisions 34 et 37). Seuls les signaux sont enregistrés.
CREATE TABLE controle_document (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lecture_id         bigint NOT NULL REFERENCES lecture (id) ON DELETE CASCADE,
    page_id            bigint REFERENCES page (id),                             -- NO ACTION, comme section.page_id
    bloc_id            bigint REFERENCES bloc (id),
    ligne_id           bigint REFERENCES ligne (id),
    cellule_id         bigint REFERENCES cellule (id),
    section_id         bigint REFERENCES section (id),
    entree_sommaire_id bigint REFERENCES entree_sommaire (id),
    renvoi_id          bigint REFERENCES renvoi (id),
    regle              text NOT NULL CHECK (regle ~ '\S'),                      -- `manuel` : posé par une personne
    version_regle      text NOT NULL CHECK (version_regle ~ '\S'),
    message            text NOT NULL CHECK (message ~ '\S'),
    detail             jsonb CHECK (jsonb_typeof(detail) = 'object'),
    signale_le         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT controle_document_une_cible CHECK (
        num_nonnulls(page_id, bloc_id, ligne_id, cellule_id, section_id, entree_sommaire_id, renvoi_id) = 1)
);
CREATE INDEX controle_document_lecture_id ON controle_document (lecture_id);
CREATE INDEX controle_document_page_id ON controle_document (page_id);
CREATE INDEX controle_document_bloc_id ON controle_document (bloc_id);
CREATE INDEX controle_document_ligne_id ON controle_document (ligne_id);
CREATE INDEX controle_document_cellule_id ON controle_document (cellule_id);
CREATE INDEX controle_document_section_id ON controle_document (section_id);
CREATE INDEX controle_document_entree_sommaire_id ON controle_document (entree_sommaire_id);
CREATE INDEX controle_document_renvoi_id ON controle_document (renvoi_id);

-- 7. Au-dessus des couches : la décision de l'expert sur un signal (décision 35).
CREATE TABLE relecture (
    id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    controle_document_id bigint NOT NULL REFERENCES controle_document (id) ON DELETE RESTRICT,
    decision             text NOT NULL CHECK (decision IN ('juste', 'erreur_corrigee', 'erreur_ecartee')),
    raison               text NOT NULL CHECK (raison ~ '\S'),
    correction           text CHECK (correction ~ '\S'),
    relecteur            text NOT NULL CHECK (relecteur ~ '\S'),
    relu_le              timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX relecture_controle_document_id ON relecture (controle_document_id);

-- 8. Une lecture ne change plus : les déclencheurs (décision 31). Ils ne calculent rien et n'écrivent rien : ils
-- refusent.

-- Toute modification.
CREATE FUNCTION refuser_modification() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'modification refusée sur « % » : une lecture ne change plus (SCHEMA.md, décision 31)',
        TG_TABLE_NAME;
END $$;

-- Vider une table d'un coup : contournerait les déclencheurs de ligne.
CREATE FUNCTION refuser_vidage() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'TRUNCATE refusé sur « % » (SCHEMA.md, décision 31)', TG_TABLE_NAME;
END $$;

-- Toute suppression (journaux qu'on ne fait que compléter).
CREATE FUNCTION refuser_suppression() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'suppression refusée sur « % » : on n''y fait qu''ajouter (SCHEMA.md, décision 31)',
        TG_TABLE_NAME;
END $$;

-- Suppression permise seulement en cascade : quand le parent a déjà disparu. Arguments : des paires
-- (table parente, colonne qui la désigne) ; une seule paire remplie suffit (rattachement en a deux).
CREATE FUNCTION supprimer_seulement_en_cascade() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    i      integer := 0;
    valeur text;
    existe boolean;
BEGIN
    WHILE i < TG_NARGS LOOP
        valeur := to_jsonb(OLD) ->> TG_ARGV[i + 1];
        IF valeur IS NOT NULL THEN
            EXECUTE format('SELECT EXISTS (SELECT 1 FROM %I WHERE id = $1)', TG_ARGV[i]) INTO existe
                USING valeur::bigint;
            IF NOT existe THEN
                RETURN OLD;
            END IF;
        END IF;
        i := i + 2;
    END LOOP;
    RAISE EXCEPTION 'suppression refusée sur « % » : seulement avec toute sa lecture (SCHEMA.md, décision 31)',
        TG_TABLE_NAME;
END $$;

-- lecture : jamais modifiée ; sa suppression est arrêtée par la clé du journal `activation` si elle y figure.
CREATE TRIGGER lecture_figee BEFORE UPDATE ON lecture FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER lecture_pas_de_vidage BEFORE TRUNCATE ON lecture EXECUTE FUNCTION refuser_vidage();

-- Ce qu'une lecture a produit, et ce qui s'y rattache : jamais modifié, supprimé seulement en cascade.
CREATE TRIGGER page_figee BEFORE UPDATE ON page FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER page_en_cascade BEFORE DELETE ON page
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('lecture', 'lecture_id');
CREATE TRIGGER page_pas_de_vidage BEFORE TRUNCATE ON page EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER bloc_figee BEFORE UPDATE ON bloc FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER bloc_en_cascade BEFORE DELETE ON bloc
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('page', 'page_id');
CREATE TRIGGER bloc_pas_de_vidage BEFORE TRUNCATE ON bloc EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER ligne_figee BEFORE UPDATE ON ligne FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER ligne_en_cascade BEFORE DELETE ON ligne
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('bloc', 'bloc_id');
CREATE TRIGGER ligne_pas_de_vidage BEFORE TRUNCATE ON ligne EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER segment_figee BEFORE UPDATE ON segment FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER segment_en_cascade BEFORE DELETE ON segment
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('ligne', 'ligne_id');
CREATE TRIGGER segment_pas_de_vidage BEFORE TRUNCATE ON segment EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER marque_figee BEFORE UPDATE ON marque FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER marque_en_cascade BEFORE DELETE ON marque
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('ligne', 'ligne_id');
CREATE TRIGGER marque_pas_de_vidage BEFORE TRUNCATE ON marque EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER cellule_figee BEFORE UPDATE ON cellule FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER cellule_en_cascade BEFORE DELETE ON cellule
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('bloc', 'bloc_id');
CREATE TRIGGER cellule_pas_de_vidage BEFORE TRUNCATE ON cellule EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER section_figee BEFORE UPDATE ON section FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER section_en_cascade BEFORE DELETE ON section
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('lecture', 'lecture_id');
CREATE TRIGGER section_pas_de_vidage BEFORE TRUNCATE ON section EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER entree_sommaire_figee BEFORE UPDATE ON entree_sommaire
    FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER entree_sommaire_en_cascade BEFORE DELETE ON entree_sommaire
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('lecture', 'lecture_id');
CREATE TRIGGER entree_sommaire_pas_de_vidage BEFORE TRUNCATE ON entree_sommaire EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER renvoi_figee BEFORE UPDATE ON renvoi FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER renvoi_en_cascade BEFORE DELETE ON renvoi
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('ligne', 'ligne_id');
CREATE TRIGGER renvoi_pas_de_vidage BEFORE TRUNCATE ON renvoi EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER controle_document_figee BEFORE UPDATE ON controle_document
    FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER controle_document_en_cascade BEFORE DELETE ON controle_document
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('lecture', 'lecture_id');
CREATE TRIGGER controle_document_pas_de_vidage BEFORE TRUNCATE ON controle_document
    EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER rattachement_figee BEFORE UPDATE ON rattachement FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER rattachement_en_cascade BEFORE DELETE ON rattachement
    FOR EACH ROW EXECUTE FUNCTION supprimer_seulement_en_cascade('entree_sommaire', 'entree_sommaire_id',
                                                                  'renvoi', 'renvoi_id');
CREATE TRIGGER rattachement_pas_de_vidage BEFORE TRUNCATE ON rattachement EXECUTE FUNCTION refuser_vidage();

-- Les journaux : on n'y fait qu'ajouter.
CREATE TRIGGER activation_figee BEFORE UPDATE ON activation FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER activation_jamais_supprimee BEFORE DELETE ON activation
    FOR EACH ROW EXECUTE FUNCTION refuser_suppression();
CREATE TRIGGER activation_pas_de_vidage BEFORE TRUNCATE ON activation EXECUTE FUNCTION refuser_vidage();

CREATE TRIGGER relecture_figee BEFORE UPDATE ON relecture FOR EACH ROW EXECUTE FUNCTION refuser_modification();
CREATE TRIGGER relecture_jamais_supprimee BEFORE DELETE ON relecture
    FOR EACH ROW EXECUTE FUNCTION refuser_suppression();
CREATE TRIGGER relecture_pas_de_vidage BEFORE TRUNCATE ON relecture EXECUTE FUNCTION refuser_vidage();
