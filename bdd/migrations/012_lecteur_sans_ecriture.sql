-- 012 : `lecteur` ne peut rien écrire sans un geste exprès d'un administrateur (bdd/SCHEMA.md, « Les utilisateurs de
-- la base » ; décision 40). Aucune table n'est créée, aucun objet valable pour tout le serveur n'est touché : les droits
-- d'une fonction ne valent que dans la base où la migration s'applique.
-- 1. Les objets larges : leur création ne demande aucun droit sur un objet (vérification n° 4, constat a). Le droit
-- d'exécuter les trois fonctions qui en créent est retiré à tous ; le fastpath de libpq vérifie le même droit. Les
-- superutilisateurs (`couverture`) ne sont pas touchés. `lo_import` et `lo_export` sont déjà fermées par PostgreSQL.
-- 2. Le journal des transactions : `pg_logical_emit_message` y écrit, même en lecture seule. Même retrait, pour ses
-- deux formes.
-- Les réglages et le mot de passe que `lecteur` change lui-même ne relèvent d'aucune migration : PostgreSQL les permet
-- à tout rôle. Le contrôle des réglages, à chaque connexion de lecture, est dans le code (`pg.py`).

REVOKE EXECUTE ON FUNCTION pg_catalog.lo_create(oid), pg_catalog.lo_creat(integer),
                           pg_catalog.lo_from_bytea(oid, bytea) FROM PUBLIC;

REVOKE EXECUTE ON FUNCTION pg_catalog.pg_logical_emit_message(boolean, text, text, boolean),
                           pg_catalog.pg_logical_emit_message(boolean, text, bytea, boolean) FROM PUBLIC;
