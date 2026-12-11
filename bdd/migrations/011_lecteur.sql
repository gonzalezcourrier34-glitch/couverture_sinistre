-- 011 : l'utilisateur `lecteur`, qui ne peut que lire (bdd/SCHEMA.md, décision 39, et « Les utilisateurs de la base »).
-- Aucune table n'est créée. Aucun mot de passe ici : Stéphane donne le droit de connexion et le mot de passe à la main,
-- hors de Claude Code (`ALTER ROLE lecteur LOGIN;` puis `\password lecteur` dans psql).

-- 1. Le rôle vaut pour tout le serveur : il n'est créé que s'il n'existe pas encore (une autre base du même serveur,
-- par exemple une base jetable, a pu le créer). Créé sans droit de connexion.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lecteur') THEN
        CREATE ROLE lecteur NOLOGIN NOINHERIT;
    END IF;
END $$;

-- Ce qu'il n'est jamais, même s'il existait déjà avec d'autres attributs. Le droit de connexion n'est pas touché :
-- il est donné par Stéphane.
ALTER ROLE lecteur NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

-- 2. Seconde barrière : toute session de `lecteur` est en lecture seule par défaut.
ALTER ROLE lecteur SET default_transaction_read_only = on;

-- 3. Les droits : se connecter à cette base, voir le schéma, lire toutes les tables et vues présentes
-- (`migration_appliquee` comprise, créée par `--migrer` avant toute migration).
DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO lecteur', current_database());
END $$;
GRANT USAGE ON SCHEMA public TO lecteur;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO lecteur;

-- 4. Les tables et vues à venir : lisibles d'avance. Vaut pour celles que crée l'utilisateur qui applique les
-- migrations (`couverture`), c'est-à-dire toutes.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO lecteur;
