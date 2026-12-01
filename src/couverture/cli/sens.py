"""`couverture sens` : les vecteurs des garanties, et la mesure de la désignation par embeddings (DEMARCHE 7.270).

  couverture sens --indexer                                   vecteurs des garanties des contrats (mistral-embed)
  couverture sens --proches "texte" --contrat C               les garanties les plus proches d'une déclaration
  couverture sens --mesurer --jeu sept --jeu huit             rappel et taille du dossier, sans appel au modèle
  couverture sens --mesurer --jeu huit --modele mistral-large-latest --communs-de sept --banque sept
                                                              avec les chapitres communs et les voisins (7.272, 7.274)
  couverture sens --doublons                                  les doublons probables du vocabulaire (7.276)
  couverture sens --mesurer --jeu sept --modele mistral-large-latest [--appeler]
                                                              avec la désignation du modèle pour comparer : reprise
                                                              du fichier gardé, ou demandée au modèle avec --appeler
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from ..analyse import sens
from ..contrat.base import Base
from ..mesure import designation, doublons
from ..mesure.cascade import TARIFS


def ajouter(sous) -> None:
    """Déclare la commande « sens » et ses options."""
    p = sous.add_parser("sens", help="Les vecteurs des garanties et la mesure de la désignation par embeddings")
    p.add_argument("--contrat", action="append", help="Un contrat (répétable) ; défaut : tous les contrats prêts")
    p.add_argument("--indexer", action="store_true", help="Calculer les vecteurs des garanties (mistral-embed)")
    p.add_argument("--proches", metavar="TEXTE", help="Les garanties les plus proches d'une déclaration")
    p.add_argument("--variante", default="debut", choices=sens.VARIANTES + sens.PHRASES,
                   help="Avec --proches (défaut : debut)")
    p.add_argument("-k", type=int, default=8, help="Avec --proches : combien de garanties montrer")
    p.add_argument("--mesurer", action="store_true", help="Rappel et taille du dossier sur des jeux annotés")
    p.add_argument("--jeu", action="append", help="Avec --mesurer : un jeu (répétable)")
    p.add_argument("--modele", help="Avec --mesurer : comparer à la désignation de ce modèle")
    p.add_argument("--appeler", action="store_true",
                   help="Avec --modele : demander au modèle les désignations qui ne sont pas encore gardées (payant)")
    p.add_argument("--communs-de", metavar="JEU",
                   help="Avec --mesurer et --modele : ajouter les chapitres communs, tirés des désignations gardées "
                        "du modèle sur ce jeu (7.272)")
    p.add_argument("--banque", metavar="JEU",
                   help="Avec --mesurer et --modele : les voisins, d'après les désignations gardées du modèle sur ce "
                        "jeu (7.274)")
    p.add_argument("--variantes", nargs="+", choices=sens.VARIANTES + sens.PHRASES,
                   help="Avec --mesurer : les variantes à mesurer (défaut : toutes)")
    p.add_argument("--doublons", action="store_true",
                   help="Les paires de variables du vocabulaire les plus proches, et la mesure contre la relecture "
                        "de 7.140 (7.276)")
    p.add_argument("--correspondances", action="store_true",
                   help="Pour les clauses d'un --contrat, les plus proches dans les autres contrats (--vers), sans appel "
                        "(7.286)")
    p.add_argument("--vers", action="append", help="Avec --correspondances : un contrat cible (répétable ; défaut : tous)")
    p.add_argument("--clause", action="append", help="Avec --correspondances : une clause du contrat (répétable)")
    p.add_argument("--sans-souscription", action="store_true",
                   help="Avec --doublons : sans les faits de souscription, le périmètre de 7.140 (7.278)")
    p.add_argument("--details", action="store_true", help="Avec --mesurer : les cas manqués, garantie par garantie")
    p.set_defaults(executer=executer)


def _contrats(a, base: Base) -> list[str]:
    if a.contrat:
        return a.contrat
    return [c.id for c in base.contrats() if c.statut == "OK"]


def executer(a, base: Base, donnees: Path) -> int:
    """Indexer, chercher, mesurer."""
    if a.correspondances:
        return _correspondances(a, base)
    if not (a.indexer or a.proches or a.mesurer or a.doublons):
        sys.exit("Rien à faire : --indexer, --proches, --mesurer, --doublons ou --correspondances.")
    if not os.environ.get("MISTRAL_API_KEY"):
        sys.exit("Les vecteurs demandent mistral-embed : définir MISTRAL_API_KEY dans .env.")
    embed = sens.Embeddings()
    contrats = _contrats(a, base)
    if a.indexer:
        for c in contrats:
            n = sens.indexer(base, c, embed)
            p = sens.indexer_phrases(base, c, embed)
            print(f"{c} : {n['garanties']} garanties, {n['calcules']} vecteur(s) calculé(s), {n['retires']} retiré(s) ; "
                  f"{p['phrases']} phrases, {p['calcules']} calculée(s), {p['retires']} retirée(s).")
    if a.proches:
        if len(contrats) != 1:
            sys.exit("--proches demande un seul --contrat.")
        phrase = a.variante in sens.PHRASES
        index = (sens.charger_phrases if phrase else sens.charger)(base, contrats[0], a.variante)
        if not index:
            sys.exit("Pas de vecteurs pour ce contrat : `couverture sens --indexer`.")
        titres = {g.repere: g.titre for g in sens.attendu.garanties(base, contrats[0])}
        classer = sens.classer_phrases if phrase else sens.classer
        for r, s in classer(embed([a.proches])[0], index)[:a.k]:
            print(f"{s:.3f}  [{r}] {titres.get(r, '')}")
    if a.mesurer:
        if not a.jeu:
            sys.exit("--mesurer demande au moins un --jeu.")
        llm = None
        if a.appeler:
            if not a.modele:
                sys.exit("--appeler demande --modele.")
            from ..llm import MistralLLM
            # Comme `juger` : Large réfléchit avant de répondre, et sa réflexion compte dans les tokens reçus.
            llm = MistralLLM(modele=a.modele, timeout=600, max_tokens=32000)
        fixes = None
        if a.communs_de:
            if not a.modele:
                sys.exit("--communs-de demande --modele.")
            fixes = {}
            for c in contrats:
                try:
                    fixes[c] = designation.communs(base, donnees, c, a.communs_de, a.modele)
                except FileNotFoundError:
                    continue
                titres = {g.repere: g.titre for g in sens.attendu.garanties(base, c)}
                print(f"Chapitres communs de {c} (d'après « {a.communs_de} ») : "
                      + "; ".join(f"[{r}] {titres.get(r, '')}" for r in fixes[c]))
        if a.banque and not a.modele:
            sys.exit("--banque demande --modele.")
        rapport = designation.mesurer(base, donnees, contrats, a.jeu, embed, modele=a.modele, llm=llm,
                                      variantes=tuple(a.variantes or sens.VARIANTES + sens.PHRASES), communs=fixes,
                                      banque=a.banque)
        print(designation.texte(rapport, a.details))
        _cout_du_modele(rapport)
        sortie = donnees / "debug" / f"sens_mesure_{'_'.join(a.jeu)}.json"
        sortie.parent.mkdir(parents=True, exist_ok=True)
        sortie.write_text(json.dumps(_en_json(rapport), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"Rapport : {sortie}")
    if a.doublons:
        from ..analyse.prolog import VOCABULAIRE
        print(doublons.mesurer(VOCABULAIRE, embed, sans_souscription=a.sans_souscription))
    print(f"mistral-embed : {embed.tokens} tokens, environ {embed.dollars():.4f} $.")
    return 0


def _cout_du_modele(rapport: dict) -> None:
    comptes = [c for c in rapport["compte_modele"].values() if c["appels"]]
    if not comptes:
        return
    modele = rapport["modele"] or ""
    prix = next((t for nom, t in TARIFS.items() if modele.startswith(nom)), TARIFS["mistral-large"])
    envoyes, cache, recus = (sum(c[k] for c in comptes) for k in ("envoyes", "cache", "recus"))
    dollars = ((envoyes - cache) * prix[0] + cache * prix[1] + recus * prix[2]) / 1e6
    secondes = sorted(s for c in comptes for s in c["secondes"])
    print(f"{modele} : {sum(c['appels'] for c in comptes)} appels, {envoyes} tokens envoyés ({cache} en cache), "
          f"{recus} reçus, environ {dollars:.2f} $ ; durée médiane d'une désignation "
          f"{secondes[len(secondes) // 2]:.1f} s.")


def _en_json(rapport: dict) -> dict:
    return {**rapport, "jeux": {j: {"n": r["n"], "resultats": {k: vars(v) for k, v in r["resultats"].items()}}
                                for j, r in rapport["jeux"].items()}}


def _correspondances(a, base: Base) -> int:
    """La même clause d'un contrat à l'autre (7.286) : pour chaque clause du contrat, les plus proches dans les autres,
    d'après les vecteurs des phrases déjà calculés. Aucun appel à Mistral."""
    if not a.contrat or len(a.contrat) != 1:
        sys.exit("--correspondances demande un seul --contrat.")
    source_id = a.contrat[0]
    cibles = a.vers or [c.id for c in base.contrats() if c.statut == "OK" and c.id != source_id]
    source = sens.vecteurs_des_clauses(base, source_id)
    if not source:
        sys.exit(f"Pas de vecteurs de phrases pour {source_id} : `couverture sens --indexer`.")
    textes = {c.id: c.texte for c in base.clauses(source_id)}
    vecteurs = {c: sens.vecteurs_des_clauses(base, c) for c in cibles}
    textes_cibles = {c: {x.id: x.texte for x in base.clauses(c)} for c in cibles}
    for clause in a.clause or list(source):
        if clause not in source:
            print(f"[{clause}] : pas de phrases (clause hors des garanties, ou inconnue)")
            continue
        print(f"[{clause}] {_court(textes.get(clause, ''))}")
        for c in cibles:
            for k, s in sens.correspondances(source, vecteurs[c], n=1, clauses=[clause]).get(clause, []):
                print(f"    {s:.3f}  {c} [{k}] {_court(textes_cibles[c].get(k, ''))}")
    return 0


def _court(t: str, n: int = 110) -> str:
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n] + "…"
