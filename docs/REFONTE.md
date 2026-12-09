# Refonte de couverture_sinistre

## Pourquoi je reprends le projet

Dans ma première version, le système rendait un verdict : couvert, non couvert ou à préciser. Une chaîne de règles et une lecture des clauses par un LLM y arrivaient, souvent juste. Mais quand le verdict était faux, je ne savais pas où chercher, et quand il était juste, je ne savais pas toujours dire pourquoi. Un système qu'on ne peut pas expliquer ne sert pas un expert : il le remplace mal.

## Le principe

Je construis un assistant pour l'expert, pas un juge à sa place.

- **Le LLM lit, reconnaît, rédige.** Il retrouve les clauses, identifie la forme de la question, met la réponse en mots.
- **Les faits viennent du document.** Chaque affirmation renvoie à une clause, citée mot pour mot.
- **La décision revient à l'expert.** Le système prépare le dossier et ne tranche pas.

Le système parle la langue du métier : le vocabulaire des assureurs, la structure de leurs contrats (conditions générales, conditions particulières, garanties, exclusions), leur façon de raisonner d'une clause à l'autre.

Je m'inspire de la série « Enterprise Document Intelligence » de Kezhan et Angela Shi (Towards Data Science), sans chercher à l'appliquer.

## Ce que je change

- **Une base relationnelle en quatre couches** (PostgreSQL + pgvector) : le document, le métier (risques, clauses, vocabulaire), le contrat client (fictif), les sinistres. Chaque couche s'appuie sur les couches inférieures.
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

### Couche document de la base : schéma et migrations (2026-12-02)

**Quoi.**

- `bdd/SCHEMA.md` : la spécification de la base en quatre couches. La couche document y est décrite table par table (rôle, colonnes avec type et exemple, contraintes, raison des choix), avec un diagramme, des règles générales, 25 décisions et les questions ouvertes. Dix tables : `document`, `lecture`, `page`, `bloc`, `ligne`, `segment`, `cellule`, `section`, `entree_sommaire`, `renvoi` ; deux vues : `ligne_numerotee` et `table_des_matieres`.
- Un mécanisme de migration maison, sans Alembic (`src/couverture/migrations.py`) :
  - des fichiers `bdd/migrations/NNN_nom.sql`, appliqués dans l'ordre ;
  - une table de suivi `migration_appliquee` (numéro, nom, empreinte SHA-256, date) ;
  - un refus net si une migration appliquée a été modifiée (l'empreinte ignore le BOM et les fins de ligne Windows) ;
  - une transaction par migration, et un verrou pour qu'un seul `--migrer` tourne à la fois.
- Les commandes `couverture pg --etat` (n'écrit rien) et `couverture pg --migrer`.
- Six migrations : `000_vector` (pgvector) puis `001` à `005` pour les dix tables et les deux vues.
- pgvector n'est plus activé que par la migration 000 : `docker/base/init.sql` est supprimé, `initialiser()` et `--initialiser` sont retirés.

**Règles générales de la base**, écrites dans `SCHEMA.md` et vérifiées par les tests :

- chaque clé étrangère est indexée (directement, ou par une unicité qui commence par elle) ;
- une coordonnée, une dimension ou une taille est un nombre fini : ni `NaN` ni `Infinity`, que PostgreSQL laisserait passer un simple `x >= 0` ;
- un texte obligatoire a au moins un caractère visible.

**Pourquoi.** Construire la base table par table, chaque table validée avant d'être utilisée. Les migrations rendent la création de la base reproductible et traçable : on sait ce qui a été appliqué, quand, et si un fichier a changé depuis. On ne retouche jamais une migration appliquée ; on en écrit une nouvelle.

**Comment c'est vérifié.**

- Le test de schéma lit `SCHEMA.md` lui-même et le compare à la base migrée : colonnes, types, obligatoire ou facultatif, clés, unicités, index des clés étrangères, présence des contrôles, valeurs par défaut, bornes des nombres, vues. Des migrations volontairement fausses prouvent qu'il voit les écarts.
- Des tests de comportement, un fichier par migration, essaient chaque valeur interdite, chaque unicité, chaque suppression en cascade ou refusée, et le calcul des vues, sur des données fictives.
- Tous ces tests tournent dans une base jetable `couverture_test_…`, supprimée même en cas d'échec ; le code refuse de tester sur la vraie base. Ils sont sautés si PostgreSQL ne répond pas (c'est le cas dans la CI).

```bash
uv run couverture pg --etat               # 6 appliquées, 0 en attente
uv run pytest tests/test_bdd_schema.py -q
```

Constaté le 2026-12-02 : 691 tests passent, 1 sauté (Prolog, sans lien avec la base). Les migrations 000 à 005 ont été appliquées à la vraie base le 2026-12-02 à 14:01 ; `--etat` ne signale aucun problème.

**Ce que la base ne contrôle pas.** Les règles qui comparent plusieurs tables ou plusieurs lignes sont laissées au futur code d'insertion, et listées en tête de chaque migration : une lecture incomplète n'est jamais active, les rangs se suivent sans trou, une ligne tient dans son bloc, les segments couvrent toute la ligne, la grille d'un tableau n'a pas de trou, un plan n'a pas de boucle…

**Reste à faire.**

- Le code qui remplit la couche document à partir d'un PDF, avec ces contrôles.
- Les questions ouvertes de `SCHEMA.md` : le chemin du fichier sur le disque, le tableau coupé sur deux pages, les renvois vers un tableau ou une page.
- Les couches métier, contrat client et sinistres.

### Extraction des pages : mesure v3 et changement d'approche (2026-12-09)

**Quoi.** Une troisième mesure de l'extraction des pages des conditions générales, sur 21 pages natives tirées
au hasard et classées en quatre niveaux de difficulté (N1 texte simple, N2 texte avec titres, N3 tableaux simples,
N4 tableaux à fusions). Quatre outils comparés : PyMuPDF seul (M1), PyMuPDF avec le meilleur réglage de tableaux
(M1-max), PaddleOCR-VL sur l'image de la page (M2), et une combinaison des deux (M3). Cinq mesures : les lettres,
l'ordre de lecture, les tableaux (dont GriTS-Top, le code de référence de Microsoft), les cases tirées au sort
(texte et en-têtes), les titres. Les deux mesures précédentes (4 déc.) n'avaient retenu aucune méthode ; la v3
les reprend avec une vérité plus fine et des niveaux.

**Pourquoi.** Avant de remplir la couche document, je veux savoir quel outil lit quoi, et avec quelle justesse.
Chaque choix d'outil doit être une expérience chiffrée, pas une affirmation.

**Comment c'est vérifié.**

- Les critères, les seuils, les règles de sortie et le calcul sont écrits et gelés avant le passage du premier
  outil (empreintes notées).
- J'ai annoté seul les 21 pages dans une page d'annotation faite pour l'occasion (précisions 1 à 18 écrites au fil
  des cas difficiles). Toute aide de Claude sur une page est notée à part.
- La vérité est verrouillée. Un essai du calcul sur une copie de la vérité a révélé des saisies contradictoires et
  des en-têtes de rangée imbriqués : j'ai levé le verrou une fois (erratum 1), corrigé 8 pages moi-même, puis
  reposé le verrou, avant tout passage d'outil.
- Le calcul est d'abord essayé : une copie fidèle de la vérité réussit tout, une copie abîmée échoue exactement là
  où les erreurs ont été posées.
- La stabilité : deux passes de chaque outil sur 3 pages tirées donnent le même résultat au caractère près.

**Ce que ça donne** (détails dans `METRIQUES.md`).

- Le texte est bien lu partout, par l'outil gratuit le plus simple : aucune ligne manquante, aucune erreur sur
  un montant ou un pourcentage.
- Les tableaux cassent avec tous les outils : 11 tableaux sur 14 trouvés au mieux, et moins de la moitié des
  cases justes.
- Les titres échouent sur le niveau le plus fréquent (N2, 87 % des pages) : trop de titres manqués ou de faux titres.
- Régler PyMuPDF au mieux (M1-max) ne change rien.
- PaddleOCR-VL prend environ 95 s par page sur la carte graphique, contre moins d'une seconde pour PyMuPDF.

**Ma décision.** Les règles que j'avais écrites donnaient droit à une seule correction de M2. Je ne la fais pas :
mon plan général change d'approche pour les tableaux. La prose restera lue par PyMuPDF ; les tableaux passeront
par un outil dédié (Docling, Camelot en mode lattice), choisi par un aiguillage région par région que je mesurerai
aussi. La v3 devient le point de départ de ce plan. La réserve de pages gardée pour vérifier reste intacte ; les
21 pages mesurées sont désormais « vues » et ne serviront plus qu'à mettre au point.

**Ce que j'en retiens.** Annoter une vérité est long et demande des règles qu'on découvre en annotant : 18
précisions, un erratum. C'est un coût réel : environ 7 h pour les 21 pages, en 4 séances du 6 au 9 déc., soit
environ 20 min par page (de quelques minutes pour une page de texte à plus de 40 min pour un tableau à fusions),
plus environ 15 min pour l'erratum. Ce temps est estimé d'après l'historique des pages, qui ne note que les
enregistrements ; il comprend l'écriture des précisions, mais ni la préparation de la page d'annotation ni
l'écriture des critères.

**Reste à faire.**

- L'étude de faisabilité sur A et B : les informations à extraire, où elles se trouvent, et le seuil réglé sur
  les « couverts à tort ».
- La structure de la table de la couche document, avec la provenance de chaque élément.
- Essayer Docling et Camelot sur les tableaux, puis mesurer sur des pages jamais vues.
