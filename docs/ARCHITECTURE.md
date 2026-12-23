# Architecture du code

Décisions de Stéphane, architecte du projet (10 déc. 2026, mises à jour le 23 déc. 2026 après le retrait de la v4).
Mise en forme par Claude, sans rien y ajouter ; Stéphane seul modifie ce document (`CLAUDE.md`, « Règles de travail »).
Le schéma de la base est dans `bdd/SCHEMA.md`.

## Un seul produit

La v4 a été retirée de la branche `refonte` le 23 déc. 2026 ; son code est gardé sous les étiquettes Git
`v4-archive` (le site, 5 déc.) et `v4-finale` (dernier état, avec les corrections n° 58 à 60). La refonte est le seul
produit du dépôt.

La refonte est une nouvelle façon de voir le problème : comment penser un PDF, comment l'ingérer comme support de
vérité destiné à un expert.

## Les modules (`src/couverture/`)

**Point d'entrée** :

- `cli/` : la ligne de commande, une commande par fichier.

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

- `config` : la lecture de `.env` ;
- `anonymisation` : les vrais noms des assureurs repérés et masqués, d'après une liste privée jamais versionnée.

## Les couches du code

Une couche n'importe que des couches **plus basses**, jamais une plus haute ni une de même niveau, comme dans le
schéma de la base.

```
 4   cli                              point d'entrée
 3   tableau                          le suivi du projet
 2   document   schema_base
 1   migrations   pg
 0   config   anonymisation           le socle
```

## Les interdits

Les lettres sont gardées telles quelles : elles sont citées dans d'anciens commits. Les interdits b et d portaient sur
la v4 et ont disparu avec elle.

- **a.** Le socle n'importe aucun autre paquet.
- **c.** Une couche n'importe jamais une couche plus haute.
- **e.** Aucun nom privé (`_x`) n'est utilisé hors de son paquet.

## Le garde-fou

`tests/test_architecture.py` lit les imports du code (y compris ceux écrits dans une fonction) et échoue :

- si un import franchit un des interdits ;
- si un paquet nouveau n'a pas reçu sa couche.

Il ne voit pas les imports dynamiques (`importlib.import_module`), utilisés seulement par le registre de versions des
règles de lecture (`document/regles/versionnage.py`). La CI le lance avec les autres tests.