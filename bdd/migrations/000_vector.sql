-- 000 : active l'extension pgvector (bdd/SCHEMA.md, « Migrations »).
-- Sans effet si l'extension existe déjà, par exemple dans une base créée avant les migrations.
CREATE EXTENSION IF NOT EXISTS vector;
