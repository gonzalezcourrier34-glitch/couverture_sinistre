# Protocole du tirage (critères v3)

Écrit le 5 déc. 2026, **avant le tirage**, à la demande de Stéphane. Il précise la partie « Pages » des critères v3
(`criteres_extraction_v3.md`, validés et figés) sans la changer. M3 est gelée avant le tirage (`m3.md`, empreinte de
`m3.py` notée), donc rien de ce qui sera vu en classant les pages ne peut influencer ses règles.

## 1. Les pages exclues, fixées avant le tirage
- `exclues.json`, construit une fois par `exclues.py`, liste toutes les pages déjà vues, chacune avec l'essai d'où
  elle vient : les tirages des réglages (A, B, D) et de la structure (les 25 pages, qui ont aussi servi à la mise au
  point de M3) ; les pages des 288 blocs jugés à l'aveugle (H, I, J) ; toute page dont une image (entière ou en
  morceau) a été faite dans un essai, parce qu'elle a pu être montrée ; les morceaux regardés pendant la recherche
  des causes (E-2, E-112, H-5, H-9). En cas de doute, la page est exclue.
- **Toute la CG C est exclue** : ses pages sont scannées, et N5 n'est pas testé.
- Résultat : 300 pages listées (C comprise) ; **474 pages** restent à tirer (A 36, B 97, D 60, E 108, F 96, G 25, H 1,
  I 11, J 40). `exclues.json` : SHA-256 `d1fe69eb1675bc4d72c66c63d5102a33c23e55f6d9e42a1de581cfa569f61b95`.
- Le fichier ne contient que des numéros de pages : il est versionné. Il ne change plus.

## 2. L'ordre du tirage, fixé et rejouable
- **L'univers** : toutes les pages de A, B, D, E, F, G, H, I, J absentes de `exclues.json`, rangées par lettre puis
  par numéro de page.
- **L'ordre** : `random.Random(20261205).shuffle(univers)` (Python 3, graine = la date du jour). L'ordre complet
  des 474 pages est écrit dans `tirage.json` **avant** qu'une seule page soit montrée. Avec `exclues.json` et la
  graine, n'importe qui retrouve le même ordre.
- Aucun outil ne sert à choisir ni à trier les pages : seul cet ordre compte.

## 3. Le classement
- Les pages sont montrées **une à la fois, dans cet ordre**, sur une page locale qui n'affiche que l'image de la page
  (sans texte extrait, sans aucune sortie d'outil). Stéphane donne son niveau, N1 à N4, selon les définitions des
  critères v3 ; une page native prend le niveau le plus haut qu'elle contient.
- Deux autres réponses possibles, qui écartent la page : **« scannée »** (la page est une image : N5, non testé) et
  **« rien à lire »** (page blanche, ou sans texte : couverture faite d'une seule image).
- **Un classement est définitif.** Il est enregistré dans `tirage.json` dès qu'il est donné, avec l'heure, et ne
  bouge plus, même en cas d'hésitation après coup. La page de classement n'a pas de bouton « modifier » ni
  « précédent ». **En cas de doute entre deux niveaux, c'est le plus haut.**

## 4. Qui est retenu, qui est écarté
Pour chaque page classée, dans l'ordre, le code applique les critères, sans choix :
- retenue si son niveau a moins de 6 pages **et** si sa CG a moins de 2 pages dans ce niveau ;
- sinon **écartée**, avec la raison : « niveau plein » ou « déjà 2 pages de cette CG dans ce niveau ».
Les pages écartées ne sont jamais montrées aux outils. Elles ont été vues : elles rejoindront la liste des pages
exclues pour toute mesure future.

## 5. Fin du tirage, et niveau qui ne se remplit pas
- Le tirage s'arrête dès que N1, N2, N3 et N4 ont chacun 6 pages.
- **Si toutes les pages ont été montrées sans qu'un niveau atteigne 6** (N4 est sans doute rare, et la limite de 2
  pages par CG le rend plus rare encore ; H n'a plus qu'une page, I onze, G vingt-cinq), ce niveau garde ce qu'il a, et
  c'est noté comme une **limite** dans le compte rendu. Pas de nouveau tirage, pas d'autre graine, pas
  d'assouplissement de la limite de 2 pages par CG.

## 6. Le journal `tirage.json`
Il contient : la graine ; l'empreinte de `exclues.json` ; l'ordre complet des 474 pages ; puis, page après page dans
l'ordre, la réponse de Stéphane, l'heure, et le sort de la page (retenue, ou écartée avec sa raison) ; à la fin, les
pages retenues par niveau et les niveaux restés incomplets. Il ne contient que des numéros de pages et des niveaux :
il est versionné.

## 7. Après le tirage (étapes à part)
1. Vérifier que l'empreinte de `m3.py` est celle notée dans `m3.md`.
2. Page d'annotation de la vérité (Stéphane seul, sans premier jet).
3. Lancer les outils (M1, M1-max, M2, puis M3 sur la sortie de M2), l'un après l'autre, jamais deux en même temps.

## Erratum (6 déc. 2026, après le tirage)
**Erreur du protocole, écrite par Claude et non vue avant le tirage.** Le § 1 dit : « Toute la CG C est exclue : ses
pages sont scannées ». C'est faux : C a 53 pages, dont **7 seulement sont scannées** (4, 6, 7, 8, 31, 36, 53 : texte
invisible ou image pleine page) ; les **46 autres sont natives** et n'avaient jamais été montrées. Les critères v3
disaient de tirer « parmi A à J », C comprise : le protocole s'en est écarté.

**Conséquences.** Le tirage s'est fait sur 474 pages au lieu de 520, sans les 46 pages natives de C. N1 (5 pages sur
6) et N3 (4 sur 6) sont restés incomplets ; des pages de C auraient peut-être pu les compléter.

**Décision de Stéphane (choix 1).** La mesure garde le tirage tel qu'il a été fait : le protocole a été suivi à la
lettre, et aucun tirage complémentaire n'est fait (il serait décidé après avoir vu les niveaux incomplets). L'erreur
est rendue comme une **limite** dans le compte rendu. Les 46 pages natives de C, seules pages natives jamais vues du
corpus après le tirage, sont gardées comme **réserve** pour une mesure de contrôle future (`vues_apres_v3.json`).
Le texte ci-dessus n'est pas modifié.
