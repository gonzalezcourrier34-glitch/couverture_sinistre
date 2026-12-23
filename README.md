# Couverture sinistre : la refonte

Je construis un assistant pour l'expert qui dit si un contrat d'assurance habitation couvre un sinistre. Ce n'est pas
un juge à sa place : le système prépare le dossier, chaque affirmation renvoie à la phrase du contrat qui la fonde, et
la décision revient à l'expert.

> Une réponse assurée sans justification vaut moins qu'un « je ne sais pas » étayé.

Ce dépôt contient deux produits. **La v4**, mon premier jet, rendait un verdict ; elle est arrêtée depuis le 5 déc. 2026
et gardée sous l'étiquette Git `v4-archive` ([son README](docs/v4/README.md)) ; son code a été retiré de cette branche
le 23 déc. 2026, dans son dernier état gardé sous l'étiquette `v4-finale`. **La refonte**, décrite ici, reprend le
problème par le fond : comment lire un PDF de conditions générales pour qu'il devienne un support de vérité, traçable
jusqu'à sa place dans la page.

## Où en est le projet (18 déc. 2026)

- **La refonte ne dit encore rien d'un sinistre.** Elle construit d'abord la couche du document. Pour décider d'un
  sinistre aujourd'hui, il faut la v4.
- **La base est prête et vide.** PostgreSQL et pgvector, 15 migrations (000 à 014) appliquées, structure conforme à ses
  migrations (`couverture pg --comparer`). Aucune donnée réelle n'y est encore entrée : c'est le moment le moins cher
  pour corriger une règle, et j'en ai profité (voir l'exemple de la migration 014 plus bas).
- **Le plan** ([feuille de route](docs/FEUILLE_DE_ROUTE.md)) a trois parties. La Partie 1, persistance et structure,
  est close depuis le 16 déc. 2026. La Partie 2, outils et évaluation de l'extraction, commence par ses prérequis :
  - deux jeux de pages : un jeu de mise au point, sur lequel tout se règle, et un jeu de test scellé avant tout réglage ;
  - une cascade d'outils, du gratuit au payant sur les seuls échecs, chaque lecture gardée dans la base ;
  - une mesure finale avec une grille de gravité écrite avant, où un montant mal lu est une erreur critique.

| Étage | Ce que c'est | Où on en est |
|---|---|---|
| 1. Le document | Chaque élément du PDF avec sa page, sa place, l'outil qui l'a lu et les contrôles passés | schéma fait (migrations 000 à 014) ; extraction mesurée trois fois ; outil des tableaux à trouver |
| 2. Le métier | Garanties, exclusions, conditions, définitions, vocabulaire | la v4 l'a fait sans base ; à refaire en tables |
| 3. La situation | Contrats clients fictifs et sinistres | jeux de cas de la v4, partagés (`data/jeux_cas/`) |
| 4. La lecture | Des vues au-dessus des couches (éditions qui changent dans le temps) | à faire |
| 5. Le mouvement | Les trajets d'expert, enregistrés et rejouables | à définir |

Le but final, à l'étage 5, est de garder le chemin de raisonnement de l'expert, pour le rejouer et le comparer, et pas
seulement sa décision.

## Pourquoi une refonte

La v4 avait deux méthodes : traduire le contrat en règles Prolog qu'un moteur applique, puis faire juger chaque clause
par Mistral Large, citations vérifiées mot pour mot et décision calculée par le code. Sur un jeu de 60 déclarations
écrites par d'autres que moi et jamais vues, la seconde répondait juste 53 fois, sans aucun couvert à tort, contre 40
et 4,7 couverts à tort pour la première ; 51 en moyenne sur quatre passes. **Ces chiffres sont antérieurs à la règle de
vérification du 10 déc. 2026 : ils n'ont pas été vérifiés de façon indépendante**, et les bonnes réponses n'ont pas été
relues par quelqu'un du métier (erreur connue n° 8). Le détail est dans [`docs/v4/COMPRENDRE.md`](docs/v4/COMPRENDRE.md) et
[`docs/METRIQUES.md`](docs/METRIQUES.md).

Mais quand le verdict était faux, je ne savais pas où chercher, et quand il était juste, je ne savais pas toujours dire
pourquoi. Un système qu'on ne peut pas expliquer ne sert pas un expert. La refonte part donc du bas : une base où chaque
information extraite garde sa source, et une mesure de chaque erreur, en commençant par la plus coûteuse, le
« couvert à tort ». Mon journal : [`docs/REFONTE.md`](docs/REFONTE.md).

## Ce qui est mesuré et vérifié

**L'extraction des pages, mesure v3 (9 déc. 2026).** Quatre façons de lire 21 pages natives tirées au sort, contre une
vérité que j'ai annotée seul, avec des critères gelés avant le premier passage d'outil. Le texte est bien lu partout,
même par l'outil gratuit le plus simple (PyMuPDF) ; les tableaux cassent dans tous les outils (au mieux 7 tableaux
réussis sur 14, et 27 cases justes sur 64). J'ai donc changé d'approche pour les tableaux plutôt que de régler un
outil sur ces pages. Cette mesure est vérifiée (n° 1) ; le vérificateur a trouvé dans ma vérité une fusion manquante et
31 fautes de saisie, et 4 verdicts du critère des lettres changent au recalcul : la leçon est notée pour la mesure
suivante ([`docs/METRIQUES.md`](docs/METRIQUES.md), [`docs/VERIFICATIONS.md`](docs/VERIFICATIONS.md)).

**La base.** Depuis la règle du 10 déc. 2026, chaque migration a été vérifiée avant d'être appliquée à la vraie base
(010 à 014 : vérifications n° 3, 4, 10 à 12, 14 et 15). Celles appliquées avant la règle ont été vérifiées après coup
(009 : n° 2 ; 008 : n° 13) ou exemptées avec la raison notée (006 et 007) ; les migrations 000 à 005, antérieures au
registre, n'y figurent pas. Les règles de la base sont écrites dans [`bdd/SCHEMA.md`](bdd/SCHEMA.md) avant d'être
codées, et un test compare ce texte à la base migrée.

**Les tests.** 1642 tests, sans clé ni réseau ; ceux de la base tournent sur un serveur PostgreSQL de test séparé, et
échouent (au lieu d'être sautés) s'il manque. Couverture des lignes : 88,0 %. Ce sont les chiffres du
[tableau de bord](docs/TABLEAU_DE_BORD.md) du 18 déc. 2026.

**Ce qui n'est pas vérifié** est écrit aussi, dans la partie « Sans vérification » du registre : les règles
d'architecture (`docs/ARCHITECTURE.md`) et toutes les mesures antérieures au 10 déc. 2026.

## Les limites connues

Toutes les erreurs trouvées sont gardées dans [`docs/ERREURS_CONNUES.md`](docs/ERREURS_CONNUES.md), avec leur gravité
(écrite avant le classement : d'abord ce qui peut changer une décision de couverture) ; une erreur corrigée change
d'état et cite son commit, elle ne sort jamais de la liste. Au 18 déc. 2026 : 54 erreurs, 12 corrigées et 42 ouvertes ;
parmi les ouvertes, 32 dans la refonte (dont 1 haute : les tableaux, n° 10), 3 dans la mesure, commune aux deux
produits (dont 2 hautes : les bonnes réponses non relues, n° 8 ; les fautes de saisie de ma vérité v3, n° 11), et 7
héritées de la v4 (dont 5 hautes). Les principales :

- les bonnes réponses des jeux de cas n'ont pas été relues par quelqu'un du métier ;
- les tableaux des conditions générales ne sont pas encore lus de façon fiable ;
- le vérificateur indépendant est un modèle de la même famille que celui qui code (voir « Comment je travaille avec
  Claude Code »).

## Comment je travaille avec Claude Code

Je ne code pas : je suis l'architecte et je valide chaque étape. Claude Code écrit le code, propose et vérifie ; il ne
tranche jamais à ma place. Les règles sont écrites dans [`CLAUDE.md`](CLAUDE.md).

- **Moi** : l'architecture du code ([`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), que j'écris seul), celle de la base
  (`bdd/SCHEMA.md`), l'ordre des étapes, et chaque décision. Je fais moi-même les commits, les migrations de la vraie
  base et tout ce qui touche à Docker.
- **Claude Code** : un plan court avant chaque modification, les critères écrits avant le code, les tests, le tableau
  de bord à jour à chaque étape. Il lit la vraie base seulement comme `lecteur`, un rôle en lecture seule.
- **Un vérificateur indépendant** pour chaque résultat important (mesure, migration, erreur déclarée corrigée, consigne
  mise en service) : une autre session Claude Code, que je lance hors du projet, sans accès à la conversation, sur un
  serveur PostgreSQL jetable. Je vois la liste exacte des fichiers qu'elle reçoit et sa consigne mot pour mot. Elle
  écrit ses propres tests, ou son propre calcul pour une mesure, d'après la seule spécification.
- **Le tirage** : le rapport du vérificateur n'est pas cru sur parole. Pour une mesure, je regarde moi-même un tirage
  de cinq éléments fait par le code avec une graine notée ; depuis la vérification n° 13, Claude Code rejoue aussi les
  cas du rapport sur un serveur jetable neuf.
- **Les écarts** : chacun devient une erreur connue, je décide de sa gravité et de sa correction. Sur 15 vérifications
  closes, 12 ont trouvé au moins un écart ([registre](docs/VERIFICATIONS.md)).

**La limite de cette méthode.** Le vérificateur est un modèle de la même famille que celui qui code : il peut partager
ses angles morts. Ce qui l'atténue : une session neuve, sans la conversation ni les conclusions de Claude Code ; ses
propres tests, écrits d'après la seule spécification ; le tirage, qui rejoue ses cas ; des serveurs jetables neufs, où
rien ne dépend de ce que Claude Code a laissé. Ce qui ne la règle pas : seule une relecture humaine, ou un jour un
modèle d'une autre famille, apporterait un regard vraiment indépendant.

**Un exemple : la migration 014** (18 déc. 2026). Elle garantit qu'un bloc reconnu par un outil ne cite que la
réponse de cet outil faite pour son propre document et sa propre page, et elle borne la taille des réglages d'un
outil. Ses tests et la CI étaient verts. La vérification n° 14 y a trouvé deux défauts :

- **A** (erreur n° 52, haute) : la borne de taille des réglages d'un outil se contournait en copiant des valeurs déjà
  compressées (3017 et 4017 octets acceptés pour une borne de 1024), et la sauvegarde d'une telle base ne se restaurait
  plus (0 réponse sur 66) ;
- **B** (erreur n° 53, moyenne) : la suppression d'une lecture pouvait être refusée selon l'ordre dans lequel
  PostgreSQL déclenche ses cascades, ordre qui change par exemple après une restauration.

Claude Code a rejoué les 29 cas du rapport : 29 conformes. Les deux défauts ont été corrigés à la cause, avec deux
règles générales que `couverture pg --comparer` contrôle désormais sur toute base (une base qui les viole est « non
conforme »). La vérification n° 15, limitée à A et B, n'a trouvé aucun écart. La migration n'a été appliquée à la vraie
base qu'ensuite, après une sauvegarde, puis contrôlée en lecture seule.

## Installation

Python 3.12 (fixé par `.python-version`), [uv](https://docs.astral.sh/uv/) et Docker.

```bash
uv sync --extra dev
cp .env.example .env              # mots de passe PostgreSQL ; clé Mistral pour les commandes de la v4
docker compose up -d base         # la base (port 5433, local seulement)
docker compose --profile essais up -d base_essais   # le serveur de test (port 5434, en mémoire, neuf à chaque démarrage)
uv run couverture pg --migrer     # applique les migrations en attente
```

## Utilisation

```bash
uv run couverture pg --etat       # migrations appliquées et en attente (ne modifie rien)
uv run couverture pg --comparer   # la structure de la base comparée à celle de ses migrations (ne modifie rien)
uv run couverture tableau         # le tableau de bord (--tests : relance la suite et mesure la couverture)
uv run couverture scelle --empreintes DOSSIER --manifeste FICHIER   # jeu de test scellé : lancé par Stéphane seul
uv run pytest -q                  # la suite
uvx ruff check                    # le style
```

Les commandes de la v4 (`analyser`, `banc`, `juger`…) sont décrites dans [son README](docs/v4/README.md) ; elles ne
sont plus dans cette branche (étiquette `v4-finale`).

## Arborescence

```
bdd/                 la base : SCHEMA.md (la spécification), migrations/ (000 à 014), serveur/ (scripts du serveur)
src/couverture/
  document/          refonte, couche 1 : une lecture de PDF, contrôlée avant l'enregistrement
  pg.py, migrations.py, schema_base.py   refonte : connexion, migrations, comparaison de la base à ses migrations
  tableau.py         le tableau de bord
  analyse/ contrat/ redaction/ mesure/   la v4, sur SQLite
  cli/ api/          les points d'entrée (une commande, une route par fichier)
tests/               la suite (tests de base sur le serveur de test)
outils/              relevés de l'effet d'une migration sur la vraie base, lus comme `lecteur`
essais/              critères, scripts et notes de chaque mesure de la refonte
data/                jeux de cas (partagés), données de la v4 ; classement dans data/README.md
regles/              règles Prolog et vocabulaire de la v4
config/              manifestes des versions des consignes (prompts) et des règles de lecture, contrôlés par les tests
monitoring/          suivi de la v4 : bancs, journal et Grafana
docs/                feuille de route, journal, registres, tableau de bord ; docs/v4/ : les documents de la v4
deploiement/         l'image de la démonstration v4 en ligne, arrêtée (l'API seule)
```

## Les documents

| Document | Ce qu'on y trouve |
|---|---|
| [`docs/FEUILLE_DE_ROUTE.md`](docs/FEUILLE_DE_ROUTE.md) | Où en est le projet, d'où il vient, où il va |
| [`docs/REFONTE.md`](docs/REFONTE.md) | Mon journal de la refonte |
| [`bdd/SCHEMA.md`](bdd/SCHEMA.md) | La base en quatre couches, ses règles et ses décisions |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Les modules, les couches du code, les cinq interdits |
| [`docs/VERIFICATIONS.md`](docs/VERIFICATIONS.md) | Les règles de vérification et le registre des vérifications |
| [`docs/ERREURS_CONNUES.md`](docs/ERREURS_CONNUES.md) | Toutes les erreurs trouvées, avec leur état |
| [`docs/METRIQUES.md`](docs/METRIQUES.md) | Toutes les mesures, avec leurs chiffres et leurs limites |
| [`docs/TABLEAU_DE_BORD.md`](docs/TABLEAU_DE_BORD.md) | Tests, couverture, mesures, coût, erreurs, vérifications |
| [`docs/v4/COMPRENDRE.md`](docs/v4/COMPRENDRE.md) | L'histoire de la v4 racontée sans jargon |
| [`docs/v4/README.md`](docs/v4/README.md) | L'ancien README : la v4, ses méthodes, ses chiffres, sa démonstration |

Les documents de la v4 qui renvoient à « README, section N » visent [`docs/v4/README.md`](docs/v4/README.md).
