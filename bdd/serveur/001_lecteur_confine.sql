-- Script de serveur 001 : `lecteur` confiné à sa base (bdd/SCHEMA.md, « Les scripts de serveur » ; vérification
-- n° 10, constat 4a). Ce n'est pas une migration : il vaut pour tout le serveur, il n'est pas suivi par
-- `migration_appliquee`, et `couverture pg --migrer` ne le lance pas. Il est lancé comme superutilisateur, sur chaque
-- serveur : sur la vraie base, par Stéphane lui-même ; dans la CI, par une étape du workflow ; sur le serveur de test,
-- à chaque démarrage (`docker-entrypoint-initdb.d`, service `base_essais`). On peut le relancer sans effet.
-- PostgreSQL donne par défaut à tous (`PUBLIC`) le droit de se connecter à `postgres` et à `template1`, et d'y créer
-- des objets temporaires dans `postgres`. Dans ces bases, la migration 012 ne s'applique pas : `lecteur` pourrait y
-- écrire au journal des transactions (`pg_logical_emit_message`, même en lecture seule) ou y créer un grand objet,
-- recopié depuis `template1` dans toute base créée ensuite. Les superutilisateurs ne sont pas touchés. Une base
-- créée ensuite reçoit encore `CONNECT` pour `PUBLIC` : le septième contrôle de `pg.ouvrir_lecteur` refuse alors
-- toute lecture, en nommant la base.

REVOKE CONNECT ON DATABASE postgres, template1 FROM PUBLIC;

REVOKE TEMPORARY ON DATABASE postgres FROM PUBLIC;
