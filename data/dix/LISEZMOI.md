# Jeu « dix » : la désignation par le sens, de bout en bout (DEMARCHE 7.280)

Écrit le 1er décembre 2026, comme « sept » et « huit » (`data/sept/LISEZMOI.md`), pour une seule question : la
lecture des clauses reste-t-elle aussi juste, et devient-elle plus rapide, quand les garanties à juger sont choisies
par le sens (chapitres communs et phrases les plus proches, sans appel au modèle) au lieu de l'être par Mistral Large
sur le sommaire ? « sept » et « huit » ne peuvent pas y répondre : le réglage a été choisi sur le premier et vérifié
sur le second (7.272 à 7.275).

**Ce qui a été fait** (1er déc., de 13 h à 14 h). 60 déclarations écrites par trois agents Claude neufs, un par
contrat, qui n'ont lu que le texte des conditions générales et les 636 déclarations des jeux précédents ; la
répartition, les 7/7/6 et les deux déclarations à plusieurs sinistres par contrat vérifiées par le code. Second avis
par trois autres agents neufs, sans voir le premier : 41 accords stricts, 16 souples, 3 désaccords (`x-a06`,
`x-a07`, `x-d06`), arbitrés par un agent neuf : « incertain », « couvert », « couvert », l'autre réponse admise à
chaque fois. A compte donc 8 couverts, 6 non couverts, 6 incertains ; B 7, 7, 6 ; D 8, 7, 5. Toutes les citations des
deux avis retrouvées dans le texte. Je n'ai lu que ces contrôles, les comptes rendus des agents et les trois
arbitrages, pas les cas.

| Fichier | Contenu |
|---|---|
| `cas_agent.jsonl` | les 60 déclarations, leur catégorie, la réponse du premier annotateur, et le détail des sinistres quand il y en a plusieurs |
| `avis_second.jsonl` | la réponse du second annotateur, sans voir la première |
| `sinistres.jsonl`, `annotations/` | le jeu final, au format du banc (`plusieurs_sinistres` : la réponse de chaque sinistre) |

`dix` est dans `JEUX_FERMES` et dans `JEUX_JAMAIS_VUS` : `juger` ne le lance qu'avec `--mesure-finale`.

## Composition, écrite avant les cas

60 déclarations, 20 par contrat (A, B, D), réparties comme les sinistres réels (`data/repartition/`) : par contrat,
8 dégâts des eaux (au moins 4 venus d'un voisin, d'un autre logement ou de l'immeuble), 2 dommages électriques,
2 tempête, grêle ou neige, 2 responsabilité civile, 2 vol ou vandalisme, 1 bris de glace, 1 incendie ou explosion,
2 autres. 7 couverts, 7 non couverts, 6 incertains. Au moins six cas par contrat se jouent sur un détail fin.

**Nouveau : deux déclarations à plusieurs sinistres par contrat**, chaque sinistre avec sa réponse ; la réponse
d'ensemble est la réponse commune, ou « incertain » si elles diffèrent (la règle de l'API, 7.168). `juger` lit une
déclaration d'un bloc : ces cas éprouvent la désignation sur un texte mêlé, pour les deux méthodes à égalité.

## Comment

- **Trois agents Claude neufs**, un par contrat, avec le seul texte des conditions générales (tiré de la base, un
  repère par clause) et les 636 déclarations des jeux précédents (pour ne pas y retomber). Ni les règles, ni le code,
  ni les consignes, et sans savoir ce qu'on mesure.
- **Un second avis** par trois autres agents neufs, sans voir le premier. Une réponse « acceptable » de plus
  seulement si les deux l'ont proposée ; un désaccord est arbitré par un agent neuf, et dit.
- Chaque citation des deux avis retrouvée dans le texte (aux espaces et apostrophes près).

**Règle : ce jeu ne sert qu'à mesurer.** Aucun de ses cas ne sert à régler quoi que ce soit, aucun n'est corrigé
après avoir vu la réponse du système, et je ne lis pas les cas au-delà des contrôles avant la mesure.

## La mesure et ses critères, écrits avant (DEMARCHE 7.280)

Code figé et commité avant. Un passage de chaque méthode, avec les règles, sur les 60 cas, environ 13 $ :

```
foreach ($c in "assureur-a-habitation-2025","assureur-b-habitation-2017","assureur-d-habitation-2026") {
  uv run couverture juger --contrat $c --jeu dix --regles --mesure-finale
  uv run couverture juger --contrat $c --jeu dix --regles --mesure-finale --designation sens }
```

La désignation par le sens (« communs + phrases_garantie k = 15 », fixé avant) devient candidate pour le service si,
sur les 60 cas : pas plus de couverts à tort que la v4, au moins autant de réponses justes, et un temps médian par cas
plus court. Sinon la v4 reste. Rapportés sans décider : les refus à tort, la taille du dossier, le coût, les manques
de la désignation relus cas par cas.

## Mesuré le 1er décembre (DEMARCHE 7.281), donc vu

v4 : 43/60, 1 couvert à tort, 188 s par cas en médiane. Désignation par le sens : 43/60, 2 couverts à tort, 132 s.
Le critère des couverts à tort échoue d'un cas : la v4 reste. `dix` est retiré de `JEUX_JAMAIS_VUS`.
