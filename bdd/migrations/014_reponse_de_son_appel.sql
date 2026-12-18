-- 014 : une réponse ne sert qu'à son appel (bdd/SCHEMA.md, « Une réponse ne sert qu'à son appel (migration 014) » ;
-- décision 43 ; erreurs connues n° 41, 44, 45, 47 et 51 ; corrigée avant d'être appliquée, erreurs n° 52 et 53).
-- Un doublon vise la réponse retenue de son propre appel ; un bloc reconnu vise la réponse retenue de son document, de
-- sa page et de son outil : des colonnes calculées (`retenue`, `vise_une_retenue`) et des clés étrangères composées,
-- en MATCH SIMPLE, toutes leurs colonnes obligatoires sauf le lien. `bloc` reçoit `document_id` et `numero_page`,
-- écrits par le code d'insertion, tenus par des clés vers sa lecture et sa page. Les réglages n'ont de `null` à aucune
-- profondeur et font 1024 octets binaires au plus ; `outil` et `version_outil` ont la forme « outil-version ».
-- Ordre : vérifier les données existantes (arrêt sans rien changer si une ligne viole une règle), ajouter et remplir
-- les colonnes (gel de la 009 levé pour ce seul remplissage, puis remis), puis poser contrôles, unicités et clés.
-- Aucune commande de transaction ici : l'outil de migration applique tout le fichier dans une seule transaction.

-- 1. Les données existantes respectent-elles déjà les règles ?
DO $$
DECLARE
    c record;
    n bigint;
BEGIN
    FOR c IN SELECT * FROM (VALUES
        ('réponse(s) doublon ne visent pas la retenue de leur appel', '45',
         'SELECT 1 FROM reponse_outil r
          LEFT JOIN reponse_outil c ON c.id = r.doublon_de AND c.document_id = r.document_id
               AND c.numero_page = r.numero_page AND c.empreinte_image = r.empreinte_image AND c.outil = r.outil
               AND c.version_outil = r.version_outil AND c.reglages = r.reglages
               AND c.erreur IS NULL AND c.doublon_de IS NULL
          WHERE r.doublon_de IS NOT NULL AND c.id IS NULL'),
        ('bloc(s) reconnu(s) ne visent pas une retenue de leur document, de leur page et de leur outil', '41',
         'SELECT 1 FROM bloc b JOIN page p ON p.id = b.page_id JOIN lecture l ON l.id = p.lecture_id
          LEFT JOIN reponse_outil c ON c.id = b.reponse_outil_id AND c.document_id = l.document_id
               AND c.numero_page = p.numero AND c.outil = b.outil AND c.version_outil = b.version_outil
               AND c.erreur IS NULL AND c.doublon_de IS NULL
          WHERE b.reponse_outil_id IS NOT NULL AND c.id IS NULL'),
        ('réponse(s) ont une valeur null dans leurs réglages', '44',
         $q$SELECT 1 FROM reponse_outil WHERE jsonb_path_exists(reglages, 'strict $.** ? (@ == null)')$q$),
        -- Taille binaire avant compression : `reglages::text::jsonb` refait une valeur neuve, jamais compressée.
        ('réponse(s) ont des réglages de plus de 1024 octets', '51',
         'SELECT 1 FROM reponse_outil WHERE pg_column_size(reglages::text::jsonb) > 1024'),
        ('lecture(s) ont un outil ou une version hors de la forme « outil-version »', '47',
         $q$SELECT 1 FROM lecture WHERE NOT (outil ~ '^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$' AND length(outil) <= 64
            AND version_outil ~ '^[0-9][0-9A-Za-z.+-]*$' AND length(version_outil) <= 64)$q$),
        ('bloc(s) ont un outil ou une version hors de la forme « outil-version »', '47',
         $q$SELECT 1 FROM bloc WHERE NOT (outil ~ '^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$' AND length(outil) <= 64
            AND version_outil ~ '^[0-9][0-9A-Za-z.+-]*$' AND length(version_outil) <= 64)$q$),
        ('réponse(s) ont un outil ou une version hors de la forme « outil-version »', '47',
         $q$SELECT 1 FROM reponse_outil WHERE NOT (outil ~ '^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$'
            AND length(outil) <= 64 AND version_outil ~ '^[0-9][0-9A-Za-z.+-]*$' AND length(version_outil) <= 64)$q$)
    ) AS regles (motif, erreur, requete) LOOP
        EXECUTE 'SELECT count(*) FROM (' || c.requete || ') x' INTO n;
        IF n > 0 THEN
            RAISE EXCEPTION 'migration 014 refusée : % % (SCHEMA.md, erreur n° %)', n, c.motif, c.erreur;
        END IF;
    END LOOP;
END $$;

-- 2. Les colonnes nouvelles. Celles de `bloc` sont remplies depuis le parent : les blocs enregistrés ne changent plus
--    (gel de la 009), le gel est levé pour ce seul remplissage, puis remis aussitôt.
ALTER TABLE bloc ADD COLUMN document_id bigint, ADD COLUMN numero_page integer;
ALTER TABLE bloc DISABLE TRIGGER bloc_figee;
UPDATE bloc b SET document_id = l.document_id, numero_page = p.numero
FROM page p JOIN lecture l ON l.id = p.lecture_id WHERE p.id = b.page_id;
ALTER TABLE bloc ENABLE TRIGGER bloc_figee;
ALTER TABLE bloc ALTER COLUMN document_id SET NOT NULL, ALTER COLUMN numero_page SET NOT NULL;

ALTER TABLE reponse_outil
    ADD COLUMN retenue boolean NOT NULL GENERATED ALWAYS AS (erreur IS NULL AND doublon_de IS NULL) STORED,
    ADD COLUMN vise_une_retenue boolean NOT NULL GENERATED ALWAYS AS (true) STORED;
ALTER TABLE bloc ADD COLUMN vise_une_retenue boolean NOT NULL GENERATED ALWAYS AS (true) STORED;

-- 3. Les formes de nom (règle générale de SCHEMA.md), à la place des contrôles « au moins un caractère visible ».
ALTER TABLE lecture DROP CONSTRAINT lecture_outil_check, DROP CONSTRAINT lecture_version_outil_check,
    ADD CONSTRAINT lecture_outil_forme
        CHECK (outil ~ '^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$' AND length(outil) <= 64),
    ADD CONSTRAINT lecture_version_forme
        CHECK (version_outil ~ '^[0-9][0-9A-Za-z.+-]*$' AND length(version_outil) <= 64);
ALTER TABLE bloc DROP CONSTRAINT bloc_outil_check, DROP CONSTRAINT bloc_version_outil_check,
    ADD CONSTRAINT bloc_outil_forme
        CHECK (outil ~ '^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$' AND length(outil) <= 64),
    ADD CONSTRAINT bloc_version_forme
        CHECK (version_outil ~ '^[0-9][0-9A-Za-z.+-]*$' AND length(version_outil) <= 64);
ALTER TABLE reponse_outil DROP CONSTRAINT reponse_outil_outil_check, DROP CONSTRAINT reponse_outil_version_outil_check,
    ADD CONSTRAINT reponse_outil_outil_forme
        CHECK (outil ~ '^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$' AND length(outil) <= 64),
    ADD CONSTRAINT reponse_outil_version_forme
        CHECK (version_outil ~ '^[0-9][0-9A-Za-z.+-]*$' AND length(version_outil) <= 64);

-- 4. Les réglages : aucun `null`, à aucune profondeur (erreur n° 44) ; 1024 octets binaires au plus (erreur n° 51),
-- mesurés sur la valeur refaite, jamais compressée : la même réponse pour un ajout direct, `INSERT … SELECT` d'une
-- valeur rangée compressée, `COPY` et une restauration (erreur n° 52).
ALTER TABLE reponse_outil DROP CONSTRAINT reponse_outil_reglages_check1,
    ADD CONSTRAINT reponse_outil_reglages_sans_null
        CHECK (NOT jsonb_path_exists(reglages, 'strict $.** ? (@ == null)')),
    ADD CONSTRAINT reponse_outil_reglages_taille CHECK (pg_column_size(reglages::text::jsonb) <= 1024);

-- 5. Les cibles des clés composées, et l'index de `bloc.lecture_id` (règle générale des clés étrangères).
ALTER TABLE reponse_outil
    ADD CONSTRAINT reponse_outil_cle_d_appel
        UNIQUE (id, document_id, numero_page, empreinte_image, outil, version_outil, reglages, retenue),
    ADD CONSTRAINT reponse_outil_cle_de_page UNIQUE (id, document_id, numero_page, outil, version_outil, retenue);
ALTER TABLE page ADD UNIQUE (id, lecture_id, numero);
CREATE INDEX bloc_lecture_id ON bloc (lecture_id);

-- 6. Les clés composées. Les deux premières remplacent les clés simples de la 008, sans action à la suppression.
-- `bloc_document_de_sa_lecture` est vérifiée en fin de transaction, sans cascade : un bloc ne part qu'avec sa page,
-- par un seul chemin (lecture → page → bloc). Une seconde cascade lecture → bloc ferait dépendre la suppression
-- d'une lecture de l'ordre des déclencheurs de clé, donc des OID (erreur n° 53).
ALTER TABLE reponse_outil DROP CONSTRAINT reponse_outil_doublon_de_fkey,
    ADD CONSTRAINT reponse_outil_doublon_de_meme_appel
        FOREIGN KEY (doublon_de, document_id, numero_page, empreinte_image, outil, version_outil, reglages,
                     vise_une_retenue)
        REFERENCES reponse_outil (id, document_id, numero_page, empreinte_image, outil, version_outil, reglages,
                                  retenue);
ALTER TABLE bloc DROP CONSTRAINT bloc_reponse_outil_id_fkey,
    ADD CONSTRAINT bloc_reponse_de_sa_page
        FOREIGN KEY (reponse_outil_id, document_id, numero_page, outil, version_outil, vise_une_retenue)
        REFERENCES reponse_outil (id, document_id, numero_page, outil, version_outil, retenue),
    ADD CONSTRAINT bloc_document_de_sa_lecture FOREIGN KEY (lecture_id, document_id)
        REFERENCES lecture (id, document_id) DEFERRABLE INITIALLY DEFERRED,
    ADD CONSTRAINT bloc_numero_de_sa_page FOREIGN KEY (page_id, lecture_id, numero_page)
        REFERENCES page (id, lecture_id, numero) ON DELETE CASCADE;
