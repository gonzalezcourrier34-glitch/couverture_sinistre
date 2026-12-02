# Refonte de couverture_sinistre

## Pourquoi je reprends le projet

Dans ma première version, le système rendait un verdict : couvert, non couvert ou à préciser. Une chaîne de règles et une lecture des clauses par un LLM y arrivaient, souvent juste. Mais quand le verdict était faux, je ne savais pas où chercher, et quand il était juste, je ne savais pas toujours dire pourquoi. Un système qu'on ne peut pas expliquer ne sert pas un expert : il le remplace mal.

## Le principe

Je construis un assistant pour l'expert, pas un juge à sa place.

- **Le LLM lit, reconnaît, rédige.** Il retrouve les clauses, identifie la forme de la question, met la réponse en mots.
- **Les faits viennent du document.** Chaque affirmation renvoie à une clause, citée mot pour mot.
- **La décision revient à l'expert.** Le système prépare le dossier et ne tranche pas.

Le système parle la langue du métier : le vocabulaire des assureurs, la structure de leurs contrats (conditions générales, conditions particulières, garanties, exclusions), leur façon de raisonner d'une clause à l'autre.

Je m'appuie sur la série « Enterprise Document Intelligence » de Kezhan et Angela Shi (Towards Data Science), que j'apprends étape par étape en l'appliquant à un cas réel.

## Ce que je change

- **Une base relationnelle en quatre couches** (PostgreSQL + pgvector) : le document, les conditions générales, le contrat du client, le sinistre. Chaque couche ne s'appuie que sur la précédente.
- **Une table à la fois.** Chacune est validée avant qu'une autre ne s'en serve.
- **Une citation pour chaque réponse.** Sans clause exacte à citer, il n'y a pas de réponse ferme.
- **Les erreurs mesurées une par une**, en commençant par la plus coûteuse : un sinistre déclaré couvert à tort.
- **Des données clients fictives**, toujours.

## Le test que je m'impose

Pour chaque réponse, un expert doit pouvoir dire pourquoi elle est juste ou fausse, en lisant les clauses citées. Si la seule explication possible est un score de similarité, j'ai échoué.

## Journal

### Base PostgreSQL avec pgvector (2026-12-02)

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

### Connexion Python à la base PostgreSQL (2026-12-02)

**Quoi.**

- Dépendances principales : `psycopg[binary]` (3.3.9), le pilote PostgreSQL, et `pgvector` (0.5.1), pour échanger des vecteurs avec la base. Ajoutées avec `uv add`, `uv.lock` est à jour.
- `src/couverture/pg.py` :
  - `parametres()` lit `COUVERTURE_PG_HOTE` (127.0.0.1 par défaut), `_PORT` (5433), `_UTILISATEUR` (couverture), `_BASE` (couverture) et `_MOT_DE_PASSE` (obligatoire) ; erreur claire s'il manque ou si le port n'est pas un nombre ;
  - `initialiser()` active pgvector (`CREATE EXTENSION IF NOT EXISTS vector`), une fois par base ;
  - `connecter()` ouvre la connexion et déclare le type `vector`, sans rien créer ; si pgvector n'est pas activé, elle demande de lancer `couverture pg --initialiser`.
- Commande `couverture pg` : affiche l'adresse (sans le mot de passe), la version de PostgreSQL et celle de pgvector, sans rien écrire dans la base. Avec `--initialiser`, elle active d'abord pgvector.
- `tests/test_pg.py` : 6 tests sans base (réglages), 1 test sur la vraie base, sauté si elle ne répond pas ou si pgvector n'y est pas activé.
- `.env.example` : section « Base PostgreSQL + pgvector », avec les 4 réglages facultatifs en commentaire.

**Pourquoi.** Un seul point d'entrée vers la base pour le reste du code. L'activation est séparée de la connexion pour qu'une connexion ordinaire ne modifie jamais la base. Chez un hébergeur, qui n'exécute pas `docker/base/init.sql`, `couverture pg --initialiser` fait le même travail. Toujours aucune table : SQLite reste en place.

**Vérification.**

```bash
uv run couverture pg                       # PostgreSQL 18.7, pgvector 0.8.7, Connexion OK
uv run pytest tests/test_pg.py -q -rs      # 7 passent si la base tourne ; 6 et 1 sauté sinon
```

Constaté le 2026-12-02, après la séparation de `initialiser()` : 407 tests passent, 1 sauté (Prolog, sans lien avec la base). `numpy` n'est pas installé, et les vecteurs passent par `pgvector.Vector`.

**Non vérifié.** Le message de `connecter()` quand pgvector n'est pas activé : il faudrait retirer l'extension ou créer une base de test.

**Règles de travail ajoutées le même jour.** Ne jamais démarrer, arrêter ni supprimer un conteneur ou un volume Docker sans accord (`CLAUDE.md`). `.claude/settings.json` demande ta permission pour ces commandes et interdit `docker compose down -v` et `docker volume rm`.
