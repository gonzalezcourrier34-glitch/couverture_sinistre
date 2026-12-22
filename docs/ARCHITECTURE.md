# Architecture du code

Décisions de Stéphane, architecte du projet (10 déc. 2026). Mise en forme par Claude, sans rien y ajouter ; Stéphane
seul modifie ce document (`CLAUDE.md`, « Règles de travail »). Le schéma de la base est dans `bdd/SCHEMA.md`.

## Deux produits dans un même dépôt

- **La v4** reste telle quelle : c'est la version ancienne, archivée sous l'étiquette Git `v4-archive`. On ne réaligne
  pas son code sur les couches de la refonte ; ses écarts aux règles ci-dessous sont notés comme exceptions connues.
  - Exception décidée le 22 déc. 2026 (erreur n° 60) : les connexions SQLite de la v4 sont fermées, et sa base n'est plus ouverte par les commandes qui ne s'en servent pas, parce que les commandes de la refonte l'ouvraient et y laissaient une connexion ; ce que fait la v4 ne change pas.
- **La refonte** est une nouvelle façon de voir le problème, un nouveau produit, comme si c'était un nouveau projet.
  Elle travaille sur le fond : comment penser un PDF, comment l'ingérer comme support de vérité destiné à un expert.
  Son code est pensé à part ; il ne s'appuie pas sur celui de la v4.

## Les modules (`src/couverture/`)

**Points d'entrée**, qui appellent le reste :

- `cli/` : la ligne de commande, une commande par fichier ;
- `api/` : l'API FastAPI, une route par fichier.

**La v4**, sur la base SQLite :

- `analyse/` : de la déclaration à la réponse, par les deux méthodes (chaîne de règles, lecture des clauses) ;
- `contrat/` : du PDF des CG aux clauses rangées dans la base SQLite, avec l'anonymisation ;
- `redaction/` : Mistral rédige les règles Prolog d'un contrat, le code les contrôle ;
- `mesure/` : jeux de cas, bancs, jeux fermés, seuils.

**La refonte**, sur PostgreSQL :

- `document/` : la couche 1, un PDF lu tel quel (forme d'une lecture en mémoire, contrôle avant l'enregistrement,
  écriture dans la base et journal des activations, réglages des outils, versionnage des règles de lecture) ;
- `migrations` : les fichiers SQL numérotés, appliqués dans l'ordre ;
- `pg` : la connexion PostgreSQL ;
- `schema_base` : la structure de la vraie base comparée à celle de ses migrations (`couverture pg --comparer`), et
  les contrôles des règles générales lus dans le catalogue (cascades gardées, mesures de forme rangée), en lecture
  seule.

**Le suivi du projet** :

- `tableau` : le tableau de bord (`couverture tableau`) ; il lit tout le projet, sans rien modifier.

**Le socle**, qui ne dépend de rien :

- `llm` : les appels Mistral, en simple HTTP ;
- `consignes` : le versionnage des prompts ;
- `models` : les données partagées par la v4 ;
- `config` : la lecture de `.env` ;
- `texte` : la normalisation du français ;
- `progression` : la barre de progression ;
- `sqlite` : la base SQLite locale, une seule façon d'ouvrir une connexion, qui la ferme toujours (erreur n° 60) ; utilisée par la v4 et par le tableau de bord.

## Les couches du code

Une couche n'importe que des couches **plus basses**, jamais une plus haute ni une de même niveau, comme dans le
schéma de la base.

```
 4   cli   api                       points d'entrée
 3   redaction   mesure                       tableau
 2   analyse          document   schema_base
 1   contrat          migrations   pg
 0   config  texte  models  llm  consignes  progression  sqlite      le socle
     └──── v4 ────┘   └─ refonte ─┘
```

## Les cinq interdits

- **a.** Le socle n'importe aucun autre paquet.
- **b.** La refonte (`document/`, `schema_base`, `migrations`, `pg`) n'importe rien de la v4.
- **c.** Une couche n'importe jamais une couche plus haute.
- **d.** Aucun module d'analyse n'importe `mesure`.
- **e.** Aucun nom privé (`_x`) n'est utilisé hors de son paquet.

## Exceptions connues de la v4

Notées, pas corrigées : c'est le code de la version ancienne.

| Module | Ce qu'il importe | Interdit | Pourquoi c'est là |
|---|---|---|---|
| `analyse/exemples.py` | `mesure.evaluation` | c, d | La partie « préparer la banque d'exemples et protéger la mesure » est rangée dans `analyse` : elle lit les jeux fermés pour refuser un exemple trop proche d'un cas de mesure. Pas de fuite, un défaut de rangement |
| `contrat/tableaux.py` | `analyse.prolog` | c | La lecture du contrat appelle le moteur de raisonnement |
| `redaction/controles.py` | `analyse.validation._compact` | e | Une fonction privée d'`analyse` |
| `analyse/exemples.py`, `analyse/sens.py` | `llm._poster` | e | Une fonction privée du socle (trouvée par le garde-fou) |

## Le garde-fou

`tests/test_architecture.py` lit les imports du code (y compris ceux écrits dans une fonction) et échoue :

- si un import franchit un des cinq interdits hors des exceptions ci-dessus ;
- si une exception n'a plus lieu d'être (la liste reste exacte) ;
- si un paquet nouveau n'a pas reçu sa couche.

Il ne voit pas les imports dynamiques (`importlib.import_module`), utilisés seulement par les registres de versions.
La CI le lance avec les autres tests.
