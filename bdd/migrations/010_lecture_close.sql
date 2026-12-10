-- 010 : une lecture enregistrée ne se complète pas ; une réponse d'outil et un document ne changent pas
-- (bdd/SCHEMA.md, décision 38, et partie « Une lecture ne change plus »). Comme ceux de la 009, ces déclencheurs ne
-- calculent rien et n'écrivent rien, sauf `lecture.transaction`, remplie à l'insertion d'une lecture.

-- 1. La transaction qui a créé chaque lecture. Les lectures déjà présentes reçoivent 0 par la valeur par défaut de la
-- colonne au moment de l'ajouter (aucun UPDATE, donc aucun conflit avec le refus de modifier une lecture) : aucune
-- transaction n'a ce numéro, elles sont closes d'office. La valeur par défaut est retirée aussitôt.
ALTER TABLE lecture ADD COLUMN transaction xid8 NOT NULL DEFAULT '0';
ALTER TABLE lecture ALTER COLUMN transaction DROP DEFAULT;

-- Remplie par la base, quelle que soit la valeur fournie.
CREATE FUNCTION noter_transaction() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.transaction := pg_current_xact_id();
    RETURN NEW;
END $$;

CREATE TRIGGER lecture_transaction BEFORE INSERT ON lecture FOR EACH ROW EXECUTE FUNCTION noter_transaction();

-- 2. Un ajout à ce qu'une lecture a produit n'est permis que dans la transaction qui a créé la lecture. La lecture
-- est retrouvée en remontant les parents, table par table (SCHEMA.md, tableau des parents). Un parent introuvable
-- laisse passer : la clé étrangère refusera la ligne elle-même.
CREATE FUNCTION ajouter_seulement_dans_sa_transaction() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    sa_transaction xid8;
BEGIN
    CASE TG_TABLE_NAME
        WHEN 'page', 'section', 'entree_sommaire' THEN
            SELECT l.transaction INTO sa_transaction
            FROM lecture l WHERE l.id = NEW.lecture_id;
        WHEN 'bloc' THEN
            SELECT l.transaction INTO sa_transaction
            FROM page p JOIN lecture l ON l.id = p.lecture_id
            WHERE p.id = NEW.page_id;
        WHEN 'ligne', 'cellule' THEN
            SELECT l.transaction INTO sa_transaction
            FROM bloc b JOIN page p ON p.id = b.page_id JOIN lecture l ON l.id = p.lecture_id
            WHERE b.id = NEW.bloc_id;
        WHEN 'segment', 'marque', 'renvoi' THEN
            SELECT l.transaction INTO sa_transaction
            FROM ligne li JOIN bloc b ON b.id = li.bloc_id JOIN page p ON p.id = b.page_id
                 JOIN lecture l ON l.id = p.lecture_id
            WHERE li.id = NEW.ligne_id;
    END CASE;
    IF sa_transaction IS NOT NULL AND sa_transaction <> pg_current_xact_id() THEN
        RAISE EXCEPTION 'ajout refusé sur « % » : une lecture enregistrée ne se complète pas (SCHEMA.md, décision 38)',
            TG_TABLE_NAME;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER page_close BEFORE INSERT ON page
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER bloc_close BEFORE INSERT ON bloc
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER ligne_close BEFORE INSERT ON ligne
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER segment_close BEFORE INSERT ON segment
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER marque_close BEFORE INSERT ON marque
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER cellule_close BEFORE INSERT ON cellule
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER section_close BEFORE INSERT ON section
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER entree_sommaire_close BEFORE INSERT ON entree_sommaire
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();
CREATE TRIGGER renvoi_close BEFORE INSERT ON renvoi
    FOR EACH ROW EXECUTE FUNCTION ajouter_seulement_dans_sa_transaction();

-- 3. document et reponse_outil ne changent pas (décision 38) : messages propres, qui citent la décision 38.
CREATE FUNCTION refuser_changement_38() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'TRUNCATE' THEN
        RAISE EXCEPTION 'TRUNCATE refusé sur « % » (SCHEMA.md, décision 38)', TG_TABLE_NAME;
    ELSIF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'suppression refusée sur « % » : ne change plus (SCHEMA.md, décision 38)', TG_TABLE_NAME;
    END IF;
    RAISE EXCEPTION 'modification refusée sur « % » : ne change plus (SCHEMA.md, décision 38)', TG_TABLE_NAME;
END $$;

-- document : jamais modifié ; sa suppression reste permise, arrêtée par les clés étrangères (RESTRICT) dès qu'une
-- lecture ou une réponse s'y rattache.
CREATE TRIGGER document_fige BEFORE UPDATE ON document FOR EACH ROW EXECUTE FUNCTION refuser_changement_38();
CREATE TRIGGER document_pas_de_vidage BEFORE TRUNCATE ON document EXECUTE FUNCTION refuser_changement_38();

-- reponse_outil : les réponses payées, telles que reçues, pour toujours.
CREATE TRIGGER reponse_outil_figee BEFORE UPDATE ON reponse_outil
    FOR EACH ROW EXECUTE FUNCTION refuser_changement_38();
CREATE TRIGGER reponse_outil_jamais_supprimee BEFORE DELETE ON reponse_outil
    FOR EACH ROW EXECUTE FUNCTION refuser_changement_38();
CREATE TRIGGER reponse_outil_pas_de_vidage BEFORE TRUNCATE ON reponse_outil
    EXECUTE FUNCTION refuser_changement_38();
