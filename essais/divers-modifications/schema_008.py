from pathlib import Path

p = Path("bdd/SCHEMA.md")
t = p.read_text(encoding="utf-8")


def rep(ancien, nouveau):
    global t
    assert t.count(ancien) == 1, (t.count(ancien), ancien)
    t = t.replace(ancien, nouveau)


rep("créée (migrations 000 à 005) ; 006 et 007 écrites, pas encore appliquées",
    "créée (migrations 000 à 005) ; 006, 007 et 008 écrites, pas encore appliquées")
rep("""| `008_reponse_marque.sql` | `reponse_outil`, `marque`, vue `mise_en_forme` ; `bloc` : colonne `reponse_outil_id` | prévue |""",
    """| `008_reponse_marque.sql` | `reponse_outil`, `marque`, vue `mise_en_forme` ; `bloc` : colonne `reponse_outil_id` | écrite |""")
# diagramme
rep("""        text erreur "vide si réponse"
        integer duree_ms""", """        text erreur "vide si réponse"
        bigint doublon_de FK "réussite payée deux fois"
        integer duree_ms""")
rep("""    reponse_outil |o--o{ bloc : "a donné"
""", """    reponse_outil |o--o{ bloc : "a donné"
    reponse_outil |o--o{ reponse_outil : "est doublée par"
""")
# colonnes
rep("""| `contenu` | `text` | `{"pages": […]}` | La réponse exacte de l'outil, sans rien changer : blocs, rectangles, scores, Markdown ; vide si l'appel a échoué. |""",
    """| `contenu` | `text` | `{"pages": […]}` | La réponse exacte de l'outil, sans rien changer : blocs, rectangles, scores, Markdown ; vide si l'appel a échoué. C'est la réponse entière, jamais le seul texte : une page blanche reconnue a un contenu (un JSON sans bloc) et un Markdown vide. |""")
rep("""| `erreur` | `text` | `délai dépassé (120 s)` | Le message d'un appel qui a échoué ; vide si l'outil a répondu. |
""", """| `erreur` | `text` | `délai dépassé (120 s)` | Le message d'un appel qui a échoué ; vide si l'outil a répondu. |
| `doublon_de` | `bigint` | `12` | Pour une réussite payée alors qu'une réponse réussie existait déjà pour le même appel : la réponse retenue. Vide sinon. |
""")
# contraintes
rep("""- `erreur` : facultatif ; s'il est rempli, avec au moins un caractère visible.
""", """- `erreur` : facultatif ; s'il est rempli, avec au moins un caractère visible.
- `doublon_de` : facultatif, clé étrangère vers `reponse_outil(id)`.
- **Un doublon est une réussite** : `CONSTRAINT reponse_outil_doublon_reussi CHECK (doublon_de IS NULL OR contenu IS NOT NULL)` ; **jamais de lui-même** : `CONSTRAINT reponse_outil_doublon_d_une_autre CHECK (doublon_de <> id)`.
""")
rep("""WHERE erreur IS NULL;`. Les échecs n'y sont pas soumis : on peut réessayer après une erreur, jamais après un succès.""",
    """WHERE erreur IS NULL AND doublon_de IS NULL;`. Les échecs et les doublons n'y sont pas soumis : on peut réessayer après une erreur, jamais après un succès ; une seconde réussite payée quand même est gardée comme doublon.""")
rep("""selon la règle générale des clés étrangères : l'index partiel ci-dessus ne compte pas.""",
    """selon la règle générale des clés étrangères : l'index partiel ci-dessus ne compte pas. De même sur `doublon_de` (`CREATE INDEX reponse_outil_doublon_de ON reponse_outil (doublon_de);`).""")
rep("""  - chaque réponse, réussie ou non, est enregistrée **tout de suite après l'appel""",
    """  - `doublon_de` désigne une réponse retenue (réussie, elle-même sans `doublon_de`) du même appel : même `document_id`, `numero_page`, `empreinte_image`, `outil`, `version_outil` et `reglages` ;
  - chaque réponse, réussie ou non, est enregistrée **tout de suite après l'appel""")
# raisons
rep("""- **`erreur`** : un appel qui échoue (délai dépassé, refus du service) fait aussi passer à l'outil suivant de la cascade ; il doit laisser une trace, avec sa durée et son prix éventuel.
""", """- **`erreur`** : un appel qui échoue (délai dépassé, refus du service) fait aussi passer à l'outil suivant de la cascade ; il doit laisser une trace, avec sa durée et son prix éventuel.
- **Une page blanche est une réussite** : l'outil a répondu, et l'on a payé. Son contenu est la réponse entière (un JSON sans bloc), son Markdown est vide : `markdown` n'exige pas de caractère visible. Seule une réponse de zéro octet est une erreur (« réponse vide du service »).
- **`doublon_de` plutôt qu'une erreur** : si deux ingestions paient le même appel en même temps, le verrou refuse la seconde réussite. La perdre ferait disparaître son prix ; la ranger dans `erreur` fausserait la cascade (qui lit une erreur comme « l'outil a échoué » et passerait à l'outil suivant) et les comptes d'échecs, et perdrait son contenu. Marquée doublon, elle garde contenu, durée et prix, hors du verrou ; ses deux réponses mesurent au passage la stabilité de l'outil. Si les doublons deviennent fréquents, on les évitera par un verrou posé avant l'appel (`pg_advisory_lock` sur la clé de l'appel).
""")
rep("""limité aux réponses réussies. Pour que ce verrou joue,""",
    """limité aux réponses réussies et retenues ; une seconde réussite payée quand même est gardée, marquée doublon (`doublon_de`), avec son prix. Une page blanche reconnue est une réussite : un contenu, un Markdown vide. Pour que ce verrou joue,""")
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
