"""`couverture juger` : la lecture des clauses (DEMARCHE 7.188), à l'essai.

Le modèle désigne les chapitres, puis juge chaque clause attendue ; le code décide. Deux appels au modèle par
déclaration, sur un dossier de quelques milliers de mots : c'est une commande payante, à lancer aux moments
choisis. La chaîne de règles n'est pas appelée ici (`--regles` pour la contresignature, qui coûte ses appels).

  couverture juger --contrat assureur-a-habitation-2025 "De l'eau a coulé du plafond…"
  couverture juger --contrat assureur-b-habitation-2017 --jeu aveugle --cas av-b05 --cas av-b13

La référence (7.237) : `--brut` pose la même question à un seul appel, avec tout le contrat dans le message.
  couverture juger --contrat assureur-a-habitation-2025 --jeu cinq --brut

Le moteur hybride (7.259, 7.260) : `--hybride` prend à chaque moteur ce qu'il fait vite et bien. Les règles tournent
pendant qu'un modèle rapide choisit les chapitres sur le sommaire ; le grand modèle juge en plusieurs appels lancés
ensemble (`--paquets`), avec l'avocat du diable discipliné à côté d'eux ; le modèle rapide relit les obstacles des
règles ; seules les clauses oubliées sont redemandées. Il demande les règles.
  couverture juger --contrat assureur-a-habitation-2025 --jeu sept --regles --hybride

La stabilité (7.220) : repasser un jeu avec `--passage 2`, `--passage 3` (chaque passe garde son bilan et ses réponses
brutes à part), puis `couverture juger --stabilite --jeu cinq --contrat tous` compare les passes, sans appel au modèle.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from ..contrat.base import Base
from ..mesure.evaluation import JEUX_FERMES, JEUX_JAMAIS_VUS, charger_cas, en_pourcents, fichiers_jeu

# Entre deux réponses brutes du modèle, dans les fichiers gardés de `data/debug/` (relus par --rejouer).
SEPARATEUR = "\n\n=== réponse suivante ===\n\n"


def ajouter(sous) -> None:
    """Déclare la commande « juger » et ses options."""
    p = sous.add_parser("juger", help="À l'essai : juger un sinistre clause par clause (appels payants au modèle)")
    p.add_argument("--contrat", required=True)
    p.add_argument("sinistre", nargs="?", help="La déclaration ; ou bien --jeu et --cas")
    p.add_argument("--jeu", choices=JEUX_FERMES, help="Prendre les déclarations d'un jeu écrit à l'aveugle")
    p.add_argument("--cas", action="append", default=[], help="Un cas du jeu (répétable) ; sans --cas, tout le jeu")
    p.add_argument("--modele", default="mistral-large-latest", help="Le modèle qui désigne et qui juge")
    p.add_argument("--regles", action="store_true", help="Demander aussi la chaîne de règles, pour la contresignature")
    p.add_argument("--echantillon", type=int, default=0, metavar="N", help="Les N premiers cas du jeu seulement")
    p.add_argument("--mesure-finale", action="store_true",
                   help="Exigé pour un jeu jamais regardé (JEUX_JAMAIS_VUS), qui ne se passe qu'une fois et ne sert pas à régler")
    p.add_argument("--paralleles", type=int, default=4, metavar="N",
                   help="N cas à la fois (4 par défaut, comme le banc) : le temps d'un passage, pas celui d'un cas")
    p.add_argument("--detail", action="store_true", help="Afficher chaque jugement qui n'est pas « sans effet »")
    p.add_argument("--passage", type=int, default=1, metavar="N",
                   help="Le numéro de la passe, pour mesurer la stabilité (7.220) : à partir de 2, le bilan et les réponses "
                        "brutes sont gardés à part (suffixe _pN) ; la passe 1 est celle sans suffixe")
    p.add_argument("--brut", action="store_true",
                   help="La référence « chatbot » (7.237) : tout le contrat dans le message, un seul appel, le modèle "
                        "conclut ; pour comparer à la lecture des clauses sur les mêmes cas. Bilan au suffixe _brut")
    p.add_argument("--designation", choices=("modele", "sens"), default="modele",
                   help="Qui choisit les garanties à juger : le modèle sur le sommaire (défaut, la v4), ou « sens » : "
                        "les chapitres communs et les garanties dont une phrase ressemble le plus à la déclaration, "
                        "sans modèle (7.280). Bilan au suffixe _sens")
    p.add_argument("--contre-verification", action="store_true",
                   help="Relire chaque « couvert » pour chercher une raison de ne pas couvrir ; seules celles qui citent "
                        "la déclaration le rendent « à préciser » (7.283). Bilan au suffixe _cv")
    p.add_argument("--hybride", action="store_true",
                   help="Le moteur hybride (7.260) : règles et choix des chapitres en même temps, le choix et la relecture "
                        "des obstacles par un modèle rapide, le jugement en appels simultanés avec l'avocat discipliné. "
                        "Avec --regles ; bilan au suffixe _hybride2")
    p.add_argument("--modele-rapide", default="mistral-small-latest",
                   help="Avec --hybride : le modèle des tâches courtes (choix des chapitres, relecture des obstacles)")
    p.add_argument("--paquets", type=int, default=15, metavar="N",
                   help="Avec --hybride : au plus N clauses à juger par appel, les appels partant ensemble (0 : un seul)")
    p.add_argument("--sans-avocat", action="store_true",
                   help="Avec --hybride : sans l'avocat du diable discipliné (pour mesurer ce qu'il apporte)")
    p.add_argument("--stabilite", action="store_true",
                   help="Comparer les passes déjà faites d'un jeu (`--contrat tous` pour tous les contrats) : cas dont la "
                        "réponse change, justesse moyenne, minimale, maximale. Aucun appel au modèle")
    p.add_argument("--consigne-jugement", metavar="VERSION",
                   help="Juger avec une version archivée de la consigne de jugement (docs/consignes/clauses-jugement/"
                        "<VERSION>.txt), pour comparer deux versions sur le même jeu (7.226) ; le bilan porte le suffixe "
                        "_<VERSION>")
    p.add_argument("--deux-lectures", action="store_true",
                   help="Avec --stabilite : ce qu'aurait donné « juger deux fois, « à préciser » si les deux lectures "
                        "divergent », simulé sur chaque paire de passes déjà faites (7.249). Aucun appel au modèle")
    p.add_argument("--depuis", type=int, default=1, metavar="N",
                   help="Avec --stabilite : seulement les passes N et suivantes (celles d'un même état du code)")
    p.add_argument("--rejouer", action="store_true",
                   help="Reprendre les réponses gardées d'un passage précédent (data/debug/juger_<cas>.txt) ; seul ce "
                        "qui est nouveau (la relecture ciblée, 7.211) est demandé au modèle. Presque gratuit.")
    p.set_defaults(executer=executer)


class _Temoin:
    """Le modèle, plus la mémoire de ses réponses brutes : une réponse illisible est gardée pour être lue."""

    def __init__(self, llm, rejouees: list[str] | None = None):
        self.llm, self.reponses, self.rejouees = llm, [], list(rejouees or [])
        self.envoyes = self.recus = self.cache = 0
        self.derniere_reflexion = 0
        self.accepte_schema = getattr(llm, "accepte_schema", False)
        self._verrou = threading.Lock()

    def completer(self, systeme, message, **options):
        if self.rejouees:                              # --rejouer : la réponse d'alors, sans appel au modèle
            self.reponses.append(self.rejouees.pop(0))
            return self.reponses[-1]
        # Le moteur hybride appelle le modèle de plusieurs fils à la fois (7.260) : chaque appel a sa copie du client,
        # pour que le compte de tokens d'un appel ne soit pas lu sur un autre.
        client = copy.copy(self.llm)
        try:
            reponse = client.completer(systeme, message, **options)
        except ValueError as e:  # réponse coupée : ce qui a été reçu est dans l'erreur
            with self._verrou:
                self.reponses.append("\n".join(str(x) for x in e.args))
            raise
        usage = getattr(client, "dernier_usage", None) or {}
        with self._verrou:
            self.reponses.append(reponse)
            self.envoyes += usage.get("prompt_tokens") or 0
            self.recus += usage.get("completion_tokens") or 0
            self.cache += (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
            self.derniere_reflexion = getattr(client, "derniere_reflexion", 0)
        return reponse

    def garder(self, dossier: Path, cas: str) -> Path:
        dossier.mkdir(parents=True, exist_ok=True)
        fichier = dossier / f"juger_{cas or 'declaration'}.txt"
        fichier.write_text(SEPARATEUR.join(self.reponses), encoding="utf-8")
        return fichier


def _afficher(lecture, detail: bool) -> list[str]:
    e, lignes = lecture.etat, []
    par = {"regles": " (par les règles)", "sens": " (par le sens)"}.get(getattr(lecture, "designation", "modele"), "")
    lignes.append(f"  chapitres désignés{par} : {', '.join(lecture.designes) or 'aucun'} → {len(lecture.garanties)} "
                  f"garanties, {len(lecture.dossier)} clauses au dossier"
                  + (f" (ajoutés d'après les règles : {', '.join(lecture.ajoutes)})" if lecture.ajoutes else ""))
    for nom, js in (("couvre", e.couvrent), ("exclut", e.excluent), ("limite", e.limitent), ("à vérifier", e.a_verifier)):
        for j in js:
            suite = f" — {j.question}" if j.question else ""
            lignes.append(f"  [{nom}] {j.clause_id} : « {j.extrait_contrat[:110]} »{suite}")
            if detail and j.extrait_declaration:
                lignes.append(f"           d'après : « {j.extrait_declaration} »")
    if getattr(lecture, "paquets", 1) > 1:
        lignes.append(f"  jugement partagé en {lecture.paquets} appels simultanés")
    for point in getattr(lecture, "points", []):
        lignes.append(f"  point à confirmer (avocat du diable) — {point}")
    if lecture.appelees:
        lignes.append(f"  garanties ajoutées au dossier, le modèle en ayant jugé une clause : {', '.join(lecture.appelees)}")
    if lecture.relancees:
        lignes.append(f"  clauses redemandées au modèle (un appel de plus) : {', '.join(lecture.relancees[:12])}")
    if e.manquants:
        lignes.append(f"  ! clauses attendues sans jugement : {', '.join(e.manquants[:12])}")
    lignes += [f"  ! jugement écarté — {d}" for d in e.defauts[:8]]
    for ligne in lecture.arbitrage:
        lignes.append(f"  relecture ciblée — {ligne}")
    plaidoirie = getattr(lecture, "plaidoirie", None)
    if plaidoirie is not None:
        if not plaidoirie.raisons:
            lignes.append("  avocat du diable : aucune raison de refuser ne tient")
        for r in plaidoirie.raisons:
            lignes.append(f"  avocat du diable — [{r.effet}] {r.clause_id} : « {r.extrait_contrat[:110]} »"
                          + (f" — {r.question}" if r.question else ""))
        lignes += [f"  avocat du diable, raison écartée — {d}" for d in plaidoirie.defauts[:4]]
    if lecture.desaccord:
        lignes.append(f"  ! {lecture.desaccord}")
    return lignes


@dataclass
class _Passage:
    """Ce qui vaut pour tous les cas d'un passage : la commande, la base, où garder les réponses, la chaîne de règles
    si on la demande, et le suffixe des fichiers gardés (_pN, _<version>, _brut)."""

    a: argparse.Namespace
    base: Base
    donnees: Path
    passe: str
    brut: bool
    chaine: object = None
    sens: object = None                     # le désignateur par le sens (7.280), avec --designation sens

    def nom(self, c: dict) -> str:
        """Le nom sous lequel les réponses brutes d'un cas sont gardées dans `data/debug/`."""
        return (c["id"] or "declaration") + ("_rejeu" if self.a.rejouer else "") + self.passe


def executer(a, base: Base, donnees: Path) -> int:
    """Juge une déclaration, ou des cas d'un jeu (avec la réponse attendue en regard)."""
    if getattr(a, "stabilite", False):
        if not a.jeu:
            sys.exit("--stabilite demande --jeu.")
        contrat = None if a.contrat == "tous" else a.contrat
        if getattr(a, "deux_lectures", False):
            print(deux_lectures(donnees, a.jeu, a.modele, contrat, getattr(a, "depuis", 1)))
        else:
            print(stabilite(donnees / "debug", a.jeu, a.modele, contrat, getattr(a, "depuis", 1)))
        return 0
    passage = _Passage(a, base, donnees, *_suffixe_et_mode(a))
    cas = _cas_demandes(a, donnees)
    if a.regles:
        from .commun import chaine
        passage.chaine = chaine(base, a.contrat)
    if getattr(a, "designation", "modele") == "sens":
        from ..analyse.sens import Designateur, communs
        if not communs(a.contrat):
            print(f"Attention : pas de chapitres communs pour {a.contrat} dans config/chapitres_communs.json (7.272).")
        passage.sens = Designateur(base, a.contrat)

    depart = time.perf_counter()
    par_id: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=max(1, a.paralleles)) as pool:
        for fait in as_completed([pool.submit(_un_cas, passage, c) for c in cas]):  # dans l'ordre d'arrivée
            texte, ligne = fait.result()
            print("\n".join(texte), flush=True)
            par_id[ligne["id"]] = ligne
    lignes = [par_id[c["id"]] for c in cas]                                  # le bilan, dans l'ordre du jeu
    envoyes, recus = sum(l["envoyes"] for l in lignes), sum(l["recus"] for l in lignes)
    if a.jeu:
        print(_bilan(lignes, envoyes, recus, time.perf_counter() - depart))
        fichier = donnees / "debug" / f"juger_bilan_{a.contrat}_{a.jeu}_{a.modele}{'_rejeu' if a.rejouer else ''}{passage.passe}.json"
        fichier.write_text(json.dumps({"contrat": a.contrat, "jeu": a.jeu, "modele": a.modele, "regles": a.regles,
                                       "envoyes": envoyes, "recus": recus, "cas": lignes}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
        print(f"Bilan gardé dans {fichier}")
    return 0


def _suffixe_et_mode(a) -> tuple[str, bool]:
    """Le suffixe des fichiers du passage, et s'il s'agit de la référence `--brut`. Une version archivée de la consigne
    de jugement (`--consigne-jugement`) remplace celle du code pour tout le passage."""
    from ..analyse import clauses

    passe = f"_p{a.passage}" if getattr(a, "passage", 1) > 1 else ""
    version = getattr(a, "consigne_jugement", None)
    if version:
        archive = Path(__file__).resolve().parents[3] / "docs" / "consignes" / "clauses-jugement" / f"{version}.txt"
        if not archive.exists():
            sys.exit(f"Pas de consigne de jugement archivée en {version} ({archive}).")
        clauses.SYSTEME_JUGEMENT = archive.read_text(encoding="utf-8")
        passe = f"_{version}" + passe
    brut = getattr(a, "brut", False)
    if brut:
        if a.regles or version:
            sys.exit("--brut est la référence sans règles ni consigne de jugement : ne pas l'associer à --regles "
                     "ou --consigne-jugement.")
        passe = "_brut" + passe
    if getattr(a, "sans_avocat", False) and not getattr(a, "hybride", False):
        sys.exit("--sans-avocat règle le moteur hybride : avec --hybride.")
    if getattr(a, "contre_verification", False):
        if brut or getattr(a, "hybride", False):
            sys.exit("--contre-verification relit la lecture des clauses : sans --brut ni --hybride.")
        passe = "_cv" + passe
    if getattr(a, "designation", "modele") == "sens":
        if brut or getattr(a, "hybride", False):
            sys.exit("--designation sens remplace la désignation de la lecture des clauses : sans --brut ni --hybride.")
        passe = "_sens" + passe
    if getattr(a, "hybride", False):
        if brut or not a.regles:
            sys.exit("--hybride demande les règles (--regles), et ne s'associe pas à --brut.")
        if getattr(a, "rejouer", False):
            sys.exit("--rejouer ne s'associe pas à --hybride : deux modèles, deux suites de réponses.")
        # « _hybride » est l'essai de 7.258 (règles seules pour choisir, avocat du diable) : on ne l'écrase pas.
        passe = ("_hybride2_sans_avocat" if getattr(a, "sans_avocat", False) else "_hybride2") + passe
    return passe, brut


def _cas_demandes(a, donnees: Path) -> list[dict]:
    """Les cas à juger : ceux d'un jeu (filtrés par --cas, coupés par --echantillon), ou la déclaration donnée."""
    if a.jeu:
        if a.jeu in JEUX_JAMAIS_VUS and not a.mesure_finale and not a.rejouer:
            sys.exit(f"Le jeu « {a.jeu} » n'a jamais été regardé : il ne se passe qu'une fois, pour la mesure finale, "
                     "et ne sert pas à régler. Ajouter --mesure-finale pour le lancer en connaissance de cause.")
        cas = charger_cas(*fichiers_jeu(donnees, a.contrat, a.jeu))
        cas = [c for c in cas if not a.cas or c["id"] in a.cas]
        return cas[:a.echantillon] if a.echantillon else cas
    if a.sinistre:
        return [{"id": "", "sinistre": a.sinistre}]
    sys.exit("Donner une déclaration, ou --jeu (et --cas).")


def _un_cas(p: _Passage, c: dict) -> tuple[list[str], dict]:
    """Un cas, de bout en bout ; rend son texte et sa ligne de bilan. Chaque cas a son propre client : le compte
    des tokens d'un appel ne se mélange pas à celui d'un autre cas qui tourne en même temps."""
    from ..analyse import clauses
    from ..llm import CleRefusee, ErreurLLM, MistralLLM

    debut = time.perf_counter()
    # 32 000 : la réflexion de Mistral Large compte dans la limite, et 16 000 a coupé une réponse (7.200).
    modele = MistralLLM(modele=p.a.modele, timeout=600, max_tokens=32000)
    rejouees = None
    if p.a.rejouer:                                    # les réponses d'un passage précédent, dans l'ordre des appels
        gardees = p.donnees / "debug" / f"juger_{c['id'] or 'declaration'}{p.passe if p.brut else ''}.txt"
        if not gardees.exists():
            return [f"{c['id']} : rien à rejouer ({gardees} absent)"], _ligne_en_erreur(c)
        rejouees = gardees.read_text(encoding="utf-8").split(SEPARATEUR)
    llm = _Temoin(modele, rejouees)
    temps: dict = {}
    try:
        if p.brut:
            from ..analyse import brut
            avis = brut.lire(p.base.clauses(p.a.contrat), llm, c["sinistre"])
        else:
            # Le résultat entier des règles, pas seulement leur décision : la relecture ciblée part de leurs
            # obstacles (7.211). Les chapitres des garanties qu'elles ont trouvées s'ajoutent à la désignation (13.2).
            if getattr(p.a, "hybride", False):
                lecture = _hybride(p, c, llm, temps)
            else:
                regles = p.chaine.analyser(c["sinistre"]) if p.chaine else None
                if regles is not None:
                    temps["decision_regles"] = regles.verdict.decision.value
                lecture = clauses.lire(p.base, p.a.contrat, llm, c["sinistre"], regles=regles, garder=True,
                                       renfort=clauses.chapitres_des_regles(regles) if regles else None,
                                       designation="sens" if p.sens is not None else "modele", sens=p.sens,
                                       contre_verification=getattr(p.a, "contre_verification", False))
    except (ValueError, ErreurLLM) as e:  # réponse coupée ou illisible, ou panne du fournisseur (une erreur 520
        # a arrêté tout un passage du jeu « quatre », 7.207) : on le dit et on passe au cas suivant
        if isinstance(e, CleRefusee):  # une clé refusée vaut pour tous les cas : on s'arrête
            raise
        texte = [f"{c['id']} : pas de réponse exploitable — {str(e).splitlines()[0]}  "
                 f"[{time.perf_counter() - debut:.0f} s]",
                 f"  réponses brutes gardées dans {llm.garder(p.donnees / 'debug', p.nom(c))}"]
        return texte, _ligne_en_erreur(c, llm)
    llm.garder(p.donnees / "debug", p.nom(c))
    if p.brut:
        return _resultat_brut(p, c, avis, llm, debut)
    return _resultat_clauses(p, c, lecture, llm, modele, debut, temps)


def _hybride(p: _Passage, c: dict, llm: _Temoin, temps: dict):
    """Le moteur hybride (7.259). La chaîne de règles tourne dans son propre fil pendant que le modèle rapide choisit
    les chapitres : la lecture n'attend les règles qu'au moment de joindre leurs chapitres. Le modèle rapide relit
    aussi les obstacles des règles ; le grand modèle ne juge qu'une fois. `temps` reçoit la durée des règles, leur
    décision et leurs chapitres, et le compte du modèle rapide, pour le bilan."""
    from ..analyse import clauses
    from ..llm import MistralLLM

    rapide = _Temoin(MistralLLM(modele=p.a.modele_rapide, timeout=120, max_tokens=8000))
    temps["rapide"] = rapide

    def regles_du_cas():
        debut = time.perf_counter()
        resultat = p.chaine.analyser(c["sinistre"])
        temps["secondes_regles"] = round(time.perf_counter() - debut, 1)
        return resultat

    with ThreadPoolExecutor(max_workers=1) as fil:
        futur = fil.submit(regles_du_cas)
        lecture = clauses.lire(p.base, p.a.contrat, llm, c["sinistre"], regles=futur.result, garder=True,
                               renfort=lambda: clauses.chapitres_des_regles(futur.result()),
                               llm_designation=rapide, llm_arbitrage=rapide, paquets=getattr(p.a, "paquets", 15),
                               avocat_discipline=not getattr(p.a, "sans_avocat", False))
    resultat = futur.result()
    temps["regles"] = {"decision": resultat.verdict.decision.value,
                       "chapitres": clauses.chapitres_des_regles(resultat)}
    return lecture


def _ligne_en_erreur(c: dict, llm: _Temoin | None = None) -> dict:
    """La ligne de bilan d'un cas sans réponse : comptée comme une erreur de ce cas (leçon 217)."""
    return {"id": c["id"], "attendu": c.get("attendu"), "obtenu": "ERREUR", "juste": False,
            "envoyes": llm.envoyes if llm else 0, "cache": llm.cache if llm else 0, "recus": llm.recus if llm else 0}


def _entete(c: dict, obtenu: str, motif: str, debut: float) -> tuple[str, bool]:
    """La première ligne d'un cas (la réponse, l'attendue en regard, le motif, la durée), et si la réponse est juste
    (l'attendue, ou une réponse admise par les annotateurs)."""
    attendu = c.get("attendu")
    juste = attendu is None or obtenu == attendu or obtenu in (c.get("acceptables") or [])
    regard = f"  (attendu {attendu}{'' if juste else ' ✗'})" if attendu else ""
    return (f"{c['id'] + ' : ' if c['id'] else ''}{obtenu}{regard} — {motif}  "
            f"[{time.perf_counter() - debut:.0f} s]"), juste


def _resultat_clauses(p: _Passage, c: dict, lecture, llm: _Temoin, modele, debut: float,
                      temps: dict | None = None) -> tuple[list[str], dict]:
    """Le texte et la ligne de bilan d'une lecture des clauses."""
    temps = temps or {}
    obtenu = lecture.decision.value
    premiere, juste = _entete(c, obtenu, lecture.etat.motif, debut)
    texte = [premiere, *_afficher(lecture, p.a.detail),
             f"  tokens : {llm.envoyes} envoyés (dont {llm.cache} repris du cache), {llm.recus} reçus, en "
             f"{len(llm.reponses)} appels (réflexion du dernier : {llm.derniere_reflexion} caractères)"]
    rapide = temps.get("rapide")
    if rapide is not None:
        texte.append(f"  hybride : règles {temps.get('secondes_regles', '?')} s ({temps['regles']['decision']}, "
                     f"chapitres {', '.join(temps['regles']['chapitres']) or 'aucun'}) ; modèle rapide "
                     f"{len(rapide.reponses)} appels, {rapide.envoyes} tokens envoyés, {rapide.recus} reçus")
    return texte, {"id": c["id"], "attendu": c.get("attendu"), "obtenu": obtenu, "juste": juste,
                   "motif": lecture.etat.motif, "secondes": round(time.perf_counter() - debut, 1),
                   "envoyes": llm.envoyes, "cache": llm.cache, "recus": llm.recus, "appels": len(llm.reponses),
                   "relancees": lecture.relancees,
                   # La taille du dossier jugé (7.280) : la désignation par le sens l'agrandit, la mesure la compare.
                   "garanties": len(lecture.garanties), "dossier": len(lecture.dossier),
                   # La réponse des règles seules, pour la cascade (7.262) : sa règle d'acceptation la compare à celle de
                   # la lecture.
                   **({"decision_regles": temps.get("decision_regles") or (temps.get("regles") or {}).get("decision")}
                      if temps.get("decision_regles") or temps.get("regles") else {}),
                   # Les clauses qui fondent la réponse : pour voir, d'une passe à l'autre, si la même décision
                   # s'appuie sur les mêmes clauses (7.220).
                   "clauses": sorted({j.clause_id for j in [*lecture.etat.couvrent, *lecture.etat.excluent,
                                                            *lecture.etat.a_verifier]}),
                   # Le moteur hybride (7.257) : qui a choisi les garanties, et les clauses que l'avocat du diable a
                   # opposées à un « couvert » (absent : il n'a pas plaidé ; vide : rien ne tenait).
                   **({"designation": lecture.designation} if getattr(lecture, "designation", "modele") != "modele" else {}),
                   # Le moteur hybride (7.259) : le temps et la réponse des règles, et ce qu'a coûté le modèle rapide.
                   **({"secondes_regles": temps.get("secondes_regles"), "regles": temps.get("regles"),
                       "rapide": {"appels": len(rapide.reponses), "envoyes": rapide.envoyes, "recus": rapide.recus},
                       "paquets": getattr(lecture, "paquets", 1), "points": len(getattr(lecture, "points", []))}
                      if rapide is not None else {}),
                   **({"avocat": [r.clause_id for r in lecture.plaidoirie.raisons]}
                      if getattr(lecture, "plaidoirie", None) is not None else {})}


def _resultat_brut(p: _Passage, c: dict, avis, llm: _Temoin, debut: float) -> tuple[list[str], dict]:
    """Le texte et la ligne de bilan de la référence (7.237) : la décision du modèle telle quelle, et le compte de ses
    citations retrouvées dans le contrat."""
    obtenu = avis.decision.value
    premiere, juste = _entete(c, obtenu, "référence, un appel", debut)
    ids = [str(x.get("clause_id", "?")) for x in avis.citations]
    texte = [premiere,
             f"  cite : {', '.join(ids) or 'rien'} · extraits retrouvés dans le contrat : {avis.retrouvees} sur "
             f"{len(avis.citations)}" + (" · ! réponse ferme sans aucun extrait retrouvé" if avis.ferme_sans_preuve
                                         else "")]
    if p.a.detail and avis.justification:
        texte.append(f"  raison : {avis.justification[:400]}")
    texte.append(f"  tokens : {llm.envoyes} envoyés (dont {llm.cache} repris du cache), {llm.recus} reçus")
    return texte, {"id": c["id"], "attendu": c.get("attendu"), "obtenu": obtenu, "juste": juste,
                   "motif": "référence", "secondes": round(time.perf_counter() - debut, 1),
                   "envoyes": llm.envoyes, "cache": llm.cache, "recus": llm.recus, "appels": len(llm.reponses),
                   "clauses": sorted(set(ids)), "sans_preuve": avis.ferme_sans_preuve}


def _bilan(lignes: list[dict], envoyes: int, recus: int, secondes: float) -> str:
    """Le compte d'un passage : justes, et les deux erreurs qui ne se valent pas (couvert à tort, refus à tort)."""
    n = len(lignes)
    justes = sum(l["juste"] for l in lignes)
    a_tort = [l["id"] for l in lignes if l["obtenu"] == "COUVERT" and not l["juste"]]
    refus = [l["id"] for l in lignes if l["obtenu"] == "NON_COUVERT" and not l["juste"]]
    prudents = [l["id"] for l in lignes if l["obtenu"] in ("INCERTAIN", "ERREUR") and not l["juste"]]
    sans_preuve = [l["id"] for l in lignes if l.get("sans_preuve")]          # seulement avec --brut
    return (f"{justes}/{n} réponses justes ou admises ({en_pourcents(justes, n)}, intervalle de confiance à 95 %). "
            f"Couverts à tort : {len(a_tort)} {a_tort or ''} ; refus à tort : "
            f"{len(refus)} {refus or ''} ; « à préciser » ou erreur à la place d'une réponse : {len(prudents)} "
            f"{prudents or ''}"
            + (f"\nRéponses fermes sans aucun extrait retrouvé dans le contrat : {len(sans_preuve)} {sans_preuve}"
               if sans_preuve else "")
            + f"\nTokens : {envoyes} envoyés, {recus} reçus ; {secondes:.0f} s en tout"
            + (f", {secondes / n:.0f} s par cas." if n else "."))


def _passes(dossier: Path, jeu: str, modele: str, contrat: str | None, depuis: int) -> dict[str, dict[int, dict]]:
    """Les bilans des passes d'un jeu, par contrat puis par numéro de passe : la passe 1
    (`juger_bilan_<contrat>_<jeu>_<modele>.json`), puis `_p2`, `_p3`… ; seulement les passes `depuis` et suivantes."""
    import re

    motif = re.compile(rf"juger_bilan_(.+)_{re.escape(jeu)}_{re.escape(modele)}(?:_p(\d+))?\.json$")
    passes: dict[str, dict[int, dict]] = {}
    for f in sorted(dossier.glob(f"juger_bilan_*_{jeu}_{modele}*.json")):
        m = motif.match(f.name)
        if not m or (contrat and m.group(1) != contrat) or int(m.group(2) or 1) < depuis:
            continue
        passes.setdefault(m.group(1), {})[int(m.group(2) or 1)] = json.loads(f.read_text(encoding="utf-8"))
    return passes


def stabilite(dossier: Path, jeu: str, modele: str, contrat: str | None = None, depuis: int = 1) -> str:
    """La stabilité de la lecture des clauses sur un jeu (7.220), d'après les bilans de ses passes : la passe 1
    (`juger_bilan_<contrat>_<jeu>_<modele>.json`), puis `_p2`, `_p3`… Sur les cas présents dans toutes les passes
    d'un contrat : les cas dont la décision change, ceux dont la décision tient mais pas les clauses qui la fondent,
    et la justesse de chaque passe. Comme pour le banc de la chaîne de règles, qui passe chaque jeu trois fois."""
    passes = _passes(dossier, jeu, modele, contrat, depuis)
    if not passes:
        return f"Aucun bilan pour le jeu « {jeu} » ({modele}) dans {dossier}."
    lignes, total = [], {"cas": 0, "instables": 0, "clauses": 0, "comparables": 0}
    for c, par_passe in sorted(passes.items()):
        numeros = sorted(par_passe)
        cas = [{l["id"]: l for l in par_passe[n]["cas"]} for n in numeros]
        communs = [i for i in cas[0] if all(i in x for x in cas[1:])]
        instables = [i for i in communs if len({x[i]["obtenu"] for x in cas}) > 1]
        # Les clauses ne sont gardées au bilan que depuis 7.220 : on compare les passes qui les ont, s'il y en a deux.
        avec_clauses = lambda i: [x[i]["clauses"] for x in cas if "clauses" in x[i]]
        comparables = [i for i in communs if i not in instables and len(avec_clauses(i)) >= 2]
        autres_clauses = [i for i in comparables if len({tuple(c) for c in avec_clauses(i)}) > 1]
        justes = [sum(x[i]["juste"] for i in communs) for x in cas]
        a_tort = [sum(x[i]["obtenu"] == "COUVERT" and not x[i]["juste"] for i in communs) for x in cas]
        refus = [sum(x[i]["obtenu"] == "NON_COUVERT" and not x[i]["juste"] for i in communs) for x in cas]
        lignes.append(f"{c} · {len(numeros)} passe{'s' * (len(numeros) > 1)} ({', '.join(map(str, numeros))}) · "
                      f"{len(communs)} cas communs")
        lignes.append(f"  justes : {', '.join(map(str, justes))} (moyenne {sum(justes) / len(justes):.1f} ; "
                      f"toutes passes : {en_pourcents(sum(justes), len(communs) * len(cas))}) · "
                      f"couverts à tort : {', '.join(map(str, a_tort))} · refus à tort : {', '.join(map(str, refus))}")
        lignes.append(f"  instables : {len(instables)} sur {len(communs)}"
                      + (" — " + " ; ".join(f"{i} {' → '.join(x[i]['obtenu'] for x in cas)}" for i in instables)
                         if instables else ""))
        if comparables:
            lignes.append(f"  même décision, autres clauses : {len(autres_clauses)} sur {len(comparables)}"
                          + (f" — {', '.join(autres_clauses)}" if autres_clauses else ""))
        total["cas"] += len(communs)
        total["instables"] += len(instables)
        total["clauses"] += len(autres_clauses)
        total["comparables"] += len(comparables)
    if len(passes) > 1:
        lignes.append(f"Ensemble : {total['instables']} cas instables sur {total['cas']}"
                      + (f" ; même décision, autres clauses : {total['clauses']} sur {total['comparables']}"
                         if total["comparables"] else ""))
    return "\n".join(lignes)


def deux_lectures(donnees: Path, jeu: str, modele: str, contrat: str | None = None, depuis: int = 1) -> str:
    """Ce qu'aurait donné « juger deux fois » (7.249), sans appel au modèle : pour chaque paire de passes déjà faites
    d'un jeu, la décision des deux quand elles s'accordent, « à préciser » quand elles divergent. Un « à préciser »
    ainsi produit est juste si les annotateurs l'attendaient ou l'admettaient. Les passes comparées doivent venir d'un
    même état du code (`depuis`) ; deux passes de suite ne sont pas deux lectures tirées au même moment, mais la
    variation entre elles est celle que la double lecture devrait rattraper."""
    from itertools import combinations

    passes = _passes(donnees / "debug", jeu, modele, contrat, depuis)
    if not passes:
        return f"Aucun bilan pour le jeu « {jeu} » ({modele}) dans {donnees / 'debug'}."
    lignes, ensemble = [], {"seule": [0, 0, 0, 0], "double": [0, 0, 0, 0]}   # cas, justes, couverts à tort, refus

    def compte(cas: list[dict], cle: str, poids: float) -> list[float]:
        r = [len(cas), sum(l["juste"] for l in cas), sum(l["obtenu"] == "COUVERT" and not l["juste"] for l in cas),
             sum(l["obtenu"] == "NON_COUVERT" and not l["juste"] for l in cas)]
        for k in range(4):
            ensemble[cle][k] += r[k] * poids
        return r

    for c, par_passe in sorted(passes.items()):
        admis = {x["id"]: {x["attendu"], *x.get("acceptables", [])} for x in charger_cas(*fichiers_jeu(donnees, c, jeu))}
        numeros = sorted(par_passe)
        cas = {n: {l["id"]: l for l in par_passe[n]["cas"]} for n in numeros}
        communs = [i for i in cas[numeros[0]] if all(i in cas[n] for n in numeros) and i in admis]
        if len(numeros) < 2:
            lignes.append(f"{c} · une seule passe : rien à comparer")
            continue
        paires = list(combinations(numeros, 2))
        seules = [compte([cas[n][i] for i in communs], "seule", 1 / len(numeros)) for n in numeros]
        doubles, divergences = [], []
        for a, b in paires:
            fusion = []
            for i in communs:
                x, y = cas[a][i], cas[b][i]
                if x["obtenu"] == y["obtenu"]:
                    fusion.append(x)
                else:
                    fusion.append({"obtenu": "INCERTAIN", "juste": "INCERTAIN" in admis[i]})
            divergences.append(sum(cas[a][i]["obtenu"] != cas[b][i]["obtenu"] for i in communs))
            doubles.append(compte(fusion, "double", 1 / len(paires)))
        moy = lambda rs, k: sum(r[k] for r in rs) / len(rs)
        lignes.append(f"{c} · passes {', '.join(map(str, numeros))} · {len(communs)} cas")
        lignes.append(f"  une lecture : justes {moy(seules, 1):.1f}, couverts à tort {moy(seules, 2):.1f}, "
                      f"refus à tort {moy(seules, 3):.1f} (moyenne des passes)")
        lignes.append(f"  deux lectures : justes {moy(doubles, 1):.1f}, couverts à tort {moy(doubles, 2):.1f}, "
                      f"refus à tort {moy(doubles, 3):.1f} ({len(paires)} paire{'s' * (len(paires) > 1)} ; divergences : "
                      f"{', '.join(map(str, divergences))})")
    s, d = ensemble["seule"], ensemble["double"]
    if len(passes) > 1 and s[0]:
        lignes.append(f"Ensemble, sur {s[0]:.0f} cas : une lecture {s[1]:.1f} justes, {s[2]:.1f} couverts à tort, "
                      f"{s[3]:.1f} refus à tort ; deux lectures {d[1]:.1f} justes, {d[2]:.1f} couverts à tort, "
                      f"{d[3]:.1f} refus à tort. Le coût des appels double.")
    return "\n".join(lignes)
