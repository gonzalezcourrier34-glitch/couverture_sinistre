-- 013 : une lecture ne vise qu'elle-même, et la ligne du titre d'une section est sur la page de la section
-- (bdd/SCHEMA.md, « Une lecture ne vise qu'elle-même (migration 013) » ; décision 42 ; erreur connue n° 12).
-- `lecture_id` est ajouté à bloc, ligne, cellule, renvoi et rattachement, `page_id` à ligne : obligatoires, écrits par
-- le code d'insertion, tenus par une clé composée vers le parent. Chaque lien devient une clé composée vers
-- (id, lecture_id) de sa cible ; la ligne du titre d'une section est visée par (ligne_titre_id, page_id).
-- Ordre : vérifier les données existantes (arrêt sans rien changer si un lien vise une autre lecture), ajouter et
-- remplir les colonnes (gel de la 009 levé pour ce seul remplissage, puis remis), puis poser unicités et clés.
-- Aucune commande de transaction ici : l'outil de migration applique tout le fichier dans une seule transaction.

-- 1. Les données existantes respectent-elles déjà la règle ?
DO $$
DECLARE
    c record;
    n bigint;
BEGIN
    FOR c IN SELECT * FROM (VALUES
        ('section.page_id', 'visent une autre lecture',
         'SELECT 1 FROM section s JOIN page p ON p.id = s.page_id WHERE p.lecture_id <> s.lecture_id'),
        ('section.parent_id', 'visent une autre lecture',
         'SELECT 1 FROM section s JOIN section m ON m.id = s.parent_id WHERE m.lecture_id <> s.lecture_id'),
        ('section.ligne_titre_id', 'ont la ligne du titre sur une autre page',
         'SELECT 1 FROM section s JOIN ligne l ON l.id = s.ligne_titre_id JOIN bloc b ON b.id = l.bloc_id
          WHERE b.page_id <> s.page_id'),
        ('entree_sommaire.ligne_id', 'visent une autre lecture',
         'SELECT 1 FROM entree_sommaire e JOIN ligne l ON l.id = e.ligne_id JOIN bloc b ON b.id = l.bloc_id
          JOIN page p ON p.id = b.page_id WHERE p.lecture_id <> e.lecture_id'),
        ('entree_sommaire.section_id', 'visent une autre lecture',
         'SELECT 1 FROM entree_sommaire e JOIN section s ON s.id = e.section_id WHERE s.lecture_id <> e.lecture_id'),
        ('renvoi.section_cible_id', 'visent une autre lecture',
         'SELECT 1 FROM renvoi v JOIN ligne l ON l.id = v.ligne_id JOIN bloc b ON b.id = l.bloc_id
          JOIN page p ON p.id = b.page_id JOIN section s ON s.id = v.section_cible_id
          WHERE s.lecture_id <> p.lecture_id'),
        ('controle_document.page_id', 'visent une autre lecture',
         'SELECT 1 FROM controle_document d JOIN page p ON p.id = d.page_id WHERE p.lecture_id <> d.lecture_id'),
        ('controle_document.bloc_id', 'visent une autre lecture',
         'SELECT 1 FROM controle_document d JOIN bloc b ON b.id = d.bloc_id JOIN page p ON p.id = b.page_id
          WHERE p.lecture_id <> d.lecture_id'),
        ('controle_document.ligne_id', 'visent une autre lecture',
         'SELECT 1 FROM controle_document d JOIN ligne l ON l.id = d.ligne_id JOIN bloc b ON b.id = l.bloc_id
          JOIN page p ON p.id = b.page_id WHERE p.lecture_id <> d.lecture_id'),
        ('controle_document.cellule_id', 'visent une autre lecture',
         'SELECT 1 FROM controle_document d JOIN cellule x ON x.id = d.cellule_id JOIN bloc b ON b.id = x.bloc_id
          JOIN page p ON p.id = b.page_id WHERE p.lecture_id <> d.lecture_id'),
        ('controle_document.section_id', 'visent une autre lecture',
         'SELECT 1 FROM controle_document d JOIN section s ON s.id = d.section_id WHERE s.lecture_id <> d.lecture_id'),
        ('controle_document.entree_sommaire_id', 'visent une autre lecture',
         'SELECT 1 FROM controle_document d JOIN entree_sommaire e ON e.id = d.entree_sommaire_id
          WHERE e.lecture_id <> d.lecture_id'),
        ('controle_document.renvoi_id', 'visent une autre lecture',
         'SELECT 1 FROM controle_document d JOIN renvoi v ON v.id = d.renvoi_id JOIN ligne l ON l.id = v.ligne_id
          JOIN bloc b ON b.id = l.bloc_id JOIN page p ON p.id = b.page_id WHERE p.lecture_id <> d.lecture_id'),
        ('rattachement.section_id', 'visent une autre lecture',
         'SELECT 1 FROM rattachement r JOIN section s ON s.id = r.section_id
          LEFT JOIN entree_sommaire e ON e.id = r.entree_sommaire_id
          LEFT JOIN renvoi v ON v.id = r.renvoi_id LEFT JOIN ligne l ON l.id = v.ligne_id
          LEFT JOIN bloc b ON b.id = l.bloc_id LEFT JOIN page p ON p.id = b.page_id
          WHERE s.lecture_id <> coalesce(e.lecture_id, p.lecture_id)')
    ) AS liens (lien, motif, requete) LOOP
        EXECUTE 'SELECT count(*) FROM (' || c.requete || ') x' INTO n;
        IF n > 0 THEN
            RAISE EXCEPTION 'migration 013 refusée : % ligne(s) de % % (SCHEMA.md, erreur n° 12)', n, c.lien, c.motif;
        END IF;
    END LOOP;
END $$;

-- 2. Les colonnes nouvelles, remplies depuis le parent. Les lignes enregistrées ne changent plus (gel de la 009) :
--    le gel est levé table par table pour ce seul remplissage, puis remis aussitôt.
ALTER TABLE bloc ADD COLUMN lecture_id bigint;
ALTER TABLE ligne ADD COLUMN lecture_id bigint, ADD COLUMN page_id bigint;
ALTER TABLE cellule ADD COLUMN lecture_id bigint;
ALTER TABLE renvoi ADD COLUMN lecture_id bigint;
ALTER TABLE rattachement ADD COLUMN lecture_id bigint;

ALTER TABLE bloc DISABLE TRIGGER bloc_figee;
UPDATE bloc b SET lecture_id = p.lecture_id FROM page p WHERE p.id = b.page_id;
ALTER TABLE bloc ENABLE TRIGGER bloc_figee;

ALTER TABLE ligne DISABLE TRIGGER ligne_figee;
UPDATE ligne l SET lecture_id = b.lecture_id, page_id = b.page_id FROM bloc b WHERE b.id = l.bloc_id;
ALTER TABLE ligne ENABLE TRIGGER ligne_figee;

ALTER TABLE cellule DISABLE TRIGGER cellule_figee;
UPDATE cellule x SET lecture_id = b.lecture_id FROM bloc b WHERE b.id = x.bloc_id;
ALTER TABLE cellule ENABLE TRIGGER cellule_figee;

ALTER TABLE renvoi DISABLE TRIGGER renvoi_figee;
UPDATE renvoi v SET lecture_id = l.lecture_id FROM ligne l WHERE l.id = v.ligne_id;
ALTER TABLE renvoi ENABLE TRIGGER renvoi_figee;

ALTER TABLE rattachement DISABLE TRIGGER rattachement_figee;
UPDATE rattachement r SET lecture_id = coalesce(
    (SELECT e.lecture_id FROM entree_sommaire e WHERE e.id = r.entree_sommaire_id),
    (SELECT v.lecture_id FROM renvoi v WHERE v.id = r.renvoi_id));
ALTER TABLE rattachement ENABLE TRIGGER rattachement_figee;

ALTER TABLE bloc ALTER COLUMN lecture_id SET NOT NULL;
ALTER TABLE ligne ALTER COLUMN lecture_id SET NOT NULL, ALTER COLUMN page_id SET NOT NULL;
ALTER TABLE cellule ALTER COLUMN lecture_id SET NOT NULL;
ALTER TABLE renvoi ALTER COLUMN lecture_id SET NOT NULL;
ALTER TABLE rattachement ALTER COLUMN lecture_id SET NOT NULL;

-- 3. Les cibles : une unicité sur (id, lecture_id), que les clés composées visent.
ALTER TABLE page ADD UNIQUE (id, lecture_id);
ALTER TABLE bloc ADD UNIQUE (id, lecture_id), ADD UNIQUE (id, page_id, lecture_id);
ALTER TABLE ligne ADD UNIQUE (id, lecture_id), ADD UNIQUE (id, page_id);
ALTER TABLE cellule ADD UNIQUE (id, lecture_id);
ALTER TABLE section ADD UNIQUE (id, lecture_id);
ALTER TABLE entree_sommaire ADD UNIQUE (id, lecture_id);
ALTER TABLE renvoi ADD UNIQUE (id, lecture_id);

-- 4. Les clés composées remplacent les clés simples qu'elles contiennent, avec la même action à la suppression.
ALTER TABLE bloc DROP CONSTRAINT bloc_page_id_fkey,
    ADD CONSTRAINT bloc_page_id_meme_lecture FOREIGN KEY (page_id, lecture_id)
        REFERENCES page (id, lecture_id) ON DELETE CASCADE;
ALTER TABLE ligne DROP CONSTRAINT ligne_bloc_id_fkey,
    ADD CONSTRAINT ligne_bloc_id_meme_page FOREIGN KEY (bloc_id, page_id, lecture_id)
        REFERENCES bloc (id, page_id, lecture_id) ON DELETE CASCADE;
ALTER TABLE cellule DROP CONSTRAINT cellule_bloc_id_fkey,
    ADD CONSTRAINT cellule_bloc_id_meme_lecture FOREIGN KEY (bloc_id, lecture_id)
        REFERENCES bloc (id, lecture_id) ON DELETE CASCADE;
ALTER TABLE renvoi DROP CONSTRAINT renvoi_ligne_id_fkey,
    ADD CONSTRAINT renvoi_ligne_id_meme_lecture FOREIGN KEY (ligne_id, lecture_id)
        REFERENCES ligne (id, lecture_id) ON DELETE CASCADE,
    DROP CONSTRAINT renvoi_section_cible_id_fkey,
    ADD CONSTRAINT renvoi_section_cible_id_meme_lecture FOREIGN KEY (section_cible_id, lecture_id)
        REFERENCES section (id, lecture_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE section DROP CONSTRAINT section_page_id_fkey,
    ADD CONSTRAINT section_page_id_meme_lecture FOREIGN KEY (page_id, lecture_id)
        REFERENCES page (id, lecture_id),
    DROP CONSTRAINT section_ligne_titre_id_fkey,
    ADD CONSTRAINT section_ligne_titre_id_meme_page FOREIGN KEY (ligne_titre_id, page_id)
        REFERENCES ligne (id, page_id),
    DROP CONSTRAINT section_parent_id_fkey,
    ADD CONSTRAINT section_parent_id_meme_lecture FOREIGN KEY (parent_id, lecture_id)
        REFERENCES section (id, lecture_id) ON DELETE CASCADE;
ALTER TABLE entree_sommaire DROP CONSTRAINT entree_sommaire_ligne_id_fkey,
    ADD CONSTRAINT entree_sommaire_ligne_id_meme_lecture FOREIGN KEY (ligne_id, lecture_id)
        REFERENCES ligne (id, lecture_id),
    DROP CONSTRAINT entree_sommaire_section_id_fkey,
    ADD CONSTRAINT entree_sommaire_section_id_meme_lecture FOREIGN KEY (section_id, lecture_id)
        REFERENCES section (id, lecture_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE controle_document
    DROP CONSTRAINT controle_document_page_id_fkey,
    ADD CONSTRAINT controle_document_page_id_meme_lecture FOREIGN KEY (page_id, lecture_id)
        REFERENCES page (id, lecture_id),
    DROP CONSTRAINT controle_document_bloc_id_fkey,
    ADD CONSTRAINT controle_document_bloc_id_meme_lecture FOREIGN KEY (bloc_id, lecture_id)
        REFERENCES bloc (id, lecture_id),
    DROP CONSTRAINT controle_document_ligne_id_fkey,
    ADD CONSTRAINT controle_document_ligne_id_meme_lecture FOREIGN KEY (ligne_id, lecture_id)
        REFERENCES ligne (id, lecture_id),
    DROP CONSTRAINT controle_document_cellule_id_fkey,
    ADD CONSTRAINT controle_document_cellule_id_meme_lecture FOREIGN KEY (cellule_id, lecture_id)
        REFERENCES cellule (id, lecture_id),
    DROP CONSTRAINT controle_document_section_id_fkey,
    ADD CONSTRAINT controle_document_section_id_meme_lecture FOREIGN KEY (section_id, lecture_id)
        REFERENCES section (id, lecture_id),
    DROP CONSTRAINT controle_document_entree_sommaire_id_fkey,
    ADD CONSTRAINT controle_document_entree_sommaire_id_meme_lecture FOREIGN KEY (entree_sommaire_id, lecture_id)
        REFERENCES entree_sommaire (id, lecture_id),
    DROP CONSTRAINT controle_document_renvoi_id_fkey,
    ADD CONSTRAINT controle_document_renvoi_id_meme_lecture FOREIGN KEY (renvoi_id, lecture_id)
        REFERENCES renvoi (id, lecture_id);
ALTER TABLE rattachement
    DROP CONSTRAINT rattachement_entree_sommaire_id_fkey,
    ADD CONSTRAINT rattachement_entree_sommaire_id_meme_lecture FOREIGN KEY (entree_sommaire_id, lecture_id)
        REFERENCES entree_sommaire (id, lecture_id) ON DELETE CASCADE,
    DROP CONSTRAINT rattachement_renvoi_id_fkey,
    ADD CONSTRAINT rattachement_renvoi_id_meme_lecture FOREIGN KEY (renvoi_id, lecture_id)
        REFERENCES renvoi (id, lecture_id) ON DELETE CASCADE,
    DROP CONSTRAINT rattachement_section_id_fkey,
    ADD CONSTRAINT rattachement_section_id_meme_lecture FOREIGN KEY (section_id, lecture_id)
        REFERENCES section (id, lecture_id) DEFERRABLE INITIALLY DEFERRED;
