# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Tout le projet (code, identifiants, docs, messages de commit) est en **français** : garder cette langue.

## Commandes

```bash
uv sync --extra dev                       # installation (Python 3.12, fixé par .python-version : la suite échoue avec une autre version) ; .env depuis .env.example (MISTRAL_API_KEY…)
uv run pytest -q                          # tests : sans clé ni réseau ; ceux de base sur le serveur de test, jamais sur la vraie base
docker compose --profile essais up -d base_essais   # serveur de test séparé (port 5434, données en mémoire) : lancé par Stéphane
uv run pytest tests/test_jugement.py -q -k <motif>   # un seul fichier / un seul test
uvx ruff check                            # style (règles et exclusions dans pyproject.toml)
uv run couverture versions                # garde-fou des consignes (fait aussi par la CI)
uv run couverture <commande> --help       # ingerer, analyser, regles, rediger, banc, juger, sens, api, journal…
```

La CI (`.github/workflows/`) fait : `uv sync --extra dev --locked`, `uvx ruff@0.16.9 check`, `uv run couverture versions`, `uv run pytest -q` ; son service PostgreSQL porte la marque `couverture-essais` et les variables `COUVERTURE_PG_ESSAIS_*`. Les tests qui comparent le moteur Prolog à l'oracle Python (`tests/moteur_reference.py`) sont sautés sans SWI-Prolog (`swipl`) ; ceux qui lisent les PDF de CG sont sautés si les PDF (non versionnés) manquent.

Les commandes `banc`, `juger`, `sens --mesurer --appeler`, `rediger`, `analyser` appellent Mistral et **coûtent** (une passe `juger` : 8 à 9 centimes par cas) : ne pas les lancer sans accord. `juger --rejouer` ne paie que les appels nouveaux. Lancer les bancs l'un après l'autre, jamais en parallèle (les temps mesurés sont faussés).

## Architecture

Le système dit si un sinistre est couvert par un contrat habitation (couvert / non couvert / à préciser), en citant le contrat mot pour mot. Deux méthodes coexistent (`docs/v4/README.md`, `docs/COMPRENDRE.md`) :

1. **Chaîne de règles** (rapide, ~5 s) : `analyse/lecture.py` (Mistral Medium traduit la déclaration en faits d'un vocabulaire fermé) → vérification des faits par un autre modèle (Mistral Small) → `analyse/prolog.py` appelle le moteur `regles/moteur.pl` (logique à trois valeurs) avec les règles du contrat `regles/<contrat>.pl` → `analyse/chaine.py` compose la réponse et l'arbre de preuve.
2. **Lecture des clauses** (méthode par défaut, 2-3 min) : `analyse/clauses.py` (Mistral Large désigne les chapitres, puis juge chaque clause) ; `dossier.py` compose le dossier ; `attendu.py` liste les clauses qu'un gestionnaire doit relire et le code vérifie qu'elles ont été jugées ; `jugement.py` contrôle les citations et **calcule** la décision par une logique fixe ; la chaîne de règles **contresigne** tout « couvert ». Le modèle ne répond jamais lui-même « est-ce couvert ? ». `brut.py` est la référence « tout le contrat en un appel ».

Autres paquets de `src/couverture/` : `contrat/` (PDF → clauses, anonymisation, base SQLite `data/base.sqlite`, non versionnée), `redaction/` (Mistral Large rédige les règles d'un contrat, le code les contrôle ; propositions dans `regles/propositions/<contrat>/`), `mesure/` (jeux de cas, banc, jeu fermé, désignation), `cli/` et `api/` (une commande par fichier dans `cli/`, chacune avec `ajouter(sous)` / `executer(a, base, donnees)` enregistrée dans `COMMANDES` de `cli/__init__.py` ; une route FastAPI par fichier dans `api/routes/`). `llm.py` enveloppe les appels Mistral ; modèles choisis par variables `COUVERTURE_MODELE*` dans `.env`.

Vocabulaire des faits : `regles/vocabulaire/commun.json` + un fichier par contrat. Toute variable utilisée par une règle doit y exister.

Données (classement : `data/README.md`) : jeux de cas, partagés entre la v4 et la refonte, dans `data/jeux_cas/` : `golden/` (golden set ; partage apprentissage/test dans `golden/partage.json`), `mise_au_point/`, jeux de mesure `<jeu>/` (« quatre », « cinq »… « dix ») dont certains ne doivent être lus qu'au moment d'une mesure finale (`--mesure-finale`) ; rapports de bancs de la v4 dans `data/v4/bancs/`.

## Conventions à respecter

- **Consignes (prompts) versionnées** (`src/couverture/consignes.py`) : on ne modifie jamais le texte d'une version en service. Pour changer une consigne : modifier le texte, augmenter sa version dans `CONSIGNES`, puis `uv run couverture versions --manifeste` (réécrit `config/versions_consignes.json` et archive le texte dans `docs/consignes/<nom>/<version>.txt`, jamais réécrit). Sinon un test et la CI échouent.
- **`docs/REFONTE.md`** est le journal de la refonte, écrit par Stéphane. Claude peut proposer un brouillon d'entrée dans la conversation, mais n'écrit jamais dans `REFONTE.md` sans son accord. Les résultats chiffrés vont dans `docs/METRIQUES.md`.
- **`docs/DEMARCHE.md`** est une archive : on ne le modifie plus. Ses numéros de section (`7.NNN`, jusqu'à 7.286) restent cités dans le code, les docs et les anciens commits ; on peut les lire, sans en ajouter.
- Une règle Prolog porte toujours la phrase du contrat qu'elle traduit, mot pour mot ; une réponse ferme doit reposer sur des faits confirmés, sinon « à préciser ».
- Ne jamais écrire le vrai nom d'un assureur : les contrats sont anonymisés (« assureur-a… d »), d'après `data/contrats/noms.prive.json` (non versionné). Les PDF des CG ne sont pas versionnés (liens dans `data/contrats/SOURCES.md`).
- `perso/` est personnel et hors ruff/git : ne pas y toucher. Exception : perso/releves/ reçoit les relevés S4 et leur LISEZ-MOI ; rien d'autre dans perso/.

## Règles de travail (Stéphane pilote)

**Rôles (vérité définitive, 10 déc. 2026).** Stéphane est l'architecte et le chef d'orchestre. Il ne code pas, mais rien ne se décide ni ne s'accepte sans lui. Claude code, propose et vérifie, sans jamais trancher à sa place.

| Domaine | Ce que Stéphane possède | Son outil de contrôle | Ce que Claude doit faire |
|---|---|---|---|
| Architecture logicielle | les modules et leurs responsabilités | `docs/ARCHITECTURE.md`, écrit par Stéphane | respecter ce qui est interdit entre modules ; un écart se propose, il ne se code pas d'office |
| Architecture de la base | les tables, les liens, les règles | `bdd/SCHEMA.md` + le test qui le compare à la base | aucune table ni règle sans spécification validée dans SCHEMA.md |
| Confiance dans Claude Code | ce qui est accepté ou refusé | plan avant modification, tests verts, critères écrits avant, vérification indépendante des résultats importants | annoncer ce qui a été vérifié et ce qui ne l'a pas été |
| Métriques générales | la santé du projet | un tableau de bord : tests, couverture, mesures v3, coût Mistral, erreurs connues | le tenir à jour à chaque étape |
| Orchestration | l'ordre des étapes et les priorités | la feuille de route + son carnet | ne pas commencer une étape sans sa demande ; une étape finit par sa validation |

- Ne jamais lire ni modifier `.env`, `.env.*` (sauf `.env.example`), `deploiement/enligne.env` ni `.github/` : Stéphane les modifie lui-même.
- Quand une commande est bloquée, s'arrêter et demander à Stéphane ; ne jamais la réécrire (découpage, encodage, variable, chemin calculé) pour échapper au blocage.
- Toute liste de fichiers produite par un outil (`git`, `find`, `glob`) est filtrée de `.github/`, `.env*` (sauf `.env.example`), `deploiement/enligne.env` et des fichiers `*.prive.*` avant qu'un script n'ouvre un seul de ces fichiers.
- Ne jamais ouvrir un fichier `*.prive.*` (dont `data/contrats/noms.prive.json` et `SOURCES.prive.md`), même par un script et sans rien afficher.
- Ne jamais faire de `git commit` ni de `git push` : proposer les commandes, Stéphane les lance.
- Ne jamais supprimer de fichier sans accord explicite.
- Ne jamais démarrer, arrêter, redémarrer ni supprimer un conteneur ou un volume Docker (`docker compose up`, `stop`, `start`, `restart`, `down`, `rm`…) sans demander à Stéphane. Ne jamais lancer `docker compose down -v` ni `docker volume rm` : ces commandes effacent les données.
- Aucune commande valable pour tout le serveur PostgreSQL (rôles, paramètres, espaces de stockage : `CREATE`/`ALTER`/`DROP ROLE`, `GRANT`/`REVOKE … ON PARAMETER` ou `ON TABLESPACE`, `ALTER SYSTEM`…) sans l'accord de Stéphane : elle touche aussi le serveur de la vraie base (erreur n° 14). Le serveur de test en est exempté, seulement pour une connexion qui a passé ses deux garde-fous (adresse différente de la vraie base, marque `couverture-essais`) : il ne porte aucune vraie donnée et il est neuf à chaque démarrage.
- Ne jamais lancer `couverture pg --migrer` sans demander à Stéphane. Ne jamais modifier une migration déjà appliquée (`bdd/migrations/`) : pour changer une table, écrire une nouvelle migration.
- Toute lecture de la vraie base, par le code (`pg`, `pg --etat`, `pg --comparer`, tableau de bord) ou par un script de Claude, se connecte comme `lecteur` (`pg.parametres_lecteur()`, lecture seule, `bdd/SCHEMA.md`, décision 39), jamais comme `couverture` ; si son mot de passe manque, on s'arrête, sans repli. Seul `--migrer` passe par `couverture` sur le serveur de la vraie base ; les bases jetables sont créées sur le serveur de test. Le mot de passe de `lecteur` n'apparaît jamais : ni à l'écran, ni dans une erreur, ni dans un fichier.
- Jamais `pytest -l` (ni `--showlocals`), jamais `dataclasses.asdict()` ni `vars()` sur des paramètres de connexion : ces affichages montreraient un mot de passe (vérification n° 5, constat D).
- Toujours utiliser uv (`uv add`, `uv run`…), jamais pip.
- Avant tout appel payant à Mistral : annoncer une estimation du coût et attendre l'accord.
- Mesures : les critères sont écrits avant de mesurer ; un jeu de cas déjà vu ne sert pas de mesure.
- **Vérification indépendante** : un résultat important (liste fermée dans `docs/VERIFICATIONS.md` : mesure, migration, erreur corrigée, consigne ou règle mise en service, correction d'une vérité verrouillée, règle d'architecture) n'est présenté comme acquis qu'après une vérification notée dans ce registre. La liste exacte des fichiers envoyés au vérificateur est montrée à Stéphane avant l'envoi ; pour une mesure, le vérificateur écrit son propre calcul. Un résultat important pas encore vérifié est inscrit dans le registre, partie « Sans vérification ».
- Pas de rustine : corriger la cause, de façon générale.
- Le site v4 est arrêté depuis le 5 déc. 2026 (application Azure `couverture-demo` désactivée, rien d'effacé) et archivé sous l'étiquette Git `v4-archive` ; aucune mise en ligne de la refonte sans l'accord de Stéphane. Sur Azure, ne jamais toucher au groupe `sortiria-rg` ni à `sortiria-api` (un autre projet, en ligne).
- Ne jamais versionner les PDF des assureurs.
- Avant toute modification : proposer un plan court et attendre la validation de Stéphane. Une étape à la fois.
- Expliquer chaque changement en termes simples : quoi, pourquoi, et comment le vérifier.
- À la fin de chaque étape : régénérer le tableau de bord (`uv run couverture tableau`, `--tests` après un changement de code) et le joindre au commit.