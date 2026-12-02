# Refonte

## Base PostgreSQL avec pgvector (2026-12-02)

**Quoi.** Ajout d'un service `base` dans `docker-compose.yml` (les services `app` et `grafana` ne changent pas) :

- image `pgvector/pgvector:0.8.7-pg18-trixie` : pgvector 0.8.7, PostgreSQL 18, Debian 13 ;
- utilisateur et base `couverture` ; mot de passe lu dans `.env` (`COUVERTURE_PG_MOT_DE_PASSE`), et Docker Compose refuse de démarrer s'il manque ;
- port `127.0.0.1:5433`, ouvert en local seulement ;
- données dans le volume nommé `pgdata`, monté sur `/var/lib/postgresql` (le chemin qu'attend PostgreSQL 18) ;
- `docker/base/init.sql` active l'extension (`CREATE EXTENSION IF NOT EXISTS vector;`) quand la base est créée à vide. Pour la base déjà créée, la commande a été lancée une fois à la main.

**Pourquoi.** Préparer le stockage des embeddings dans une base faite pour ça, en vue d'un déploiement plus tard. SQLite (`data/base.sqlite`) reste en place, et rien dans le code n'utilise encore PostgreSQL.

**Choix de version.** PostgreSQL 18 plutôt que 19 : la 19 vient de sortir, la 18 a plus d'un an de correctifs et sera plus facile à trouver chez un hébergeur. Passer en 19 plus tard demandera de migrer les données.

**Vérification.**

```bash
docker compose up -d base
docker compose ps base        # doit afficher healthy
docker compose exec base psql -U couverture -c "select extversion from pg_extension where extname='vector';"   # doit afficher 0.8.7
```

Constaté le 2026-12-02 : PostgreSQL 18.7, `vector` 0.8.7, distance entre `[1,2,3]` et `[1,2,4]` = 1.

**Reste à faire.** Le code qui se connecte à la base (il lancera aussi `CREATE EXTENSION IF NOT EXISTS vector;`, car un hébergeur n'exécute pas les scripts d'initialisation) et le choix des tables.
