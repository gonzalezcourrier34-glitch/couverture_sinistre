"""Le vocabulaire complété par une proposition, et rangé (le commun, puis un fichier par contrat) : les faits nouveaux, et les événements pour lesquels on lit chaque variable."""

from __future__ import annotations

import json
from pathlib import Path

from ..analyse import lecture, prolog
from .consigne import IDENT
from .controles import feuilles, feuilles_positives
from .ecriture import exclusions


DESCRIPTIONS = {
    True: "Vocabulaire commun : le socle (événement, bien, lieu) et les variables que plusieurs contrats emploient. "
          "« plusieurs » : la variable prend une liste. « parents » : la hiérarchie des valeurs (une vitre est un "
          "élément du bâtiment). « pour » : les événements auxquels une variable s'applique. « aide » : le sens des "
          "valeurs proches, donné au modèle qui lit. « libelle » : le nom montré d'une variable ; « libelles » : "
          "celui d'une valeur, quand l'identifiant s'écrit mal. « source » : conditions_particulieres quand le "
          "contrat du client fait foi (la formule, une option) ; « par_contrat » : les valeurs propres à un "
          "contrat. Rangé par `couverture regles --ranger`.",
    False: "Variables que seules les règles de ce contrat emploient (regles/{contrat}.pl). Même format que "
           "commun.json. Rangé par `couverture regles --ranger` : une variable qu'un autre contrat se met à employer "
           "passe dans commun.json.",
}


def repartir(voc: dict) -> dict[str, dict]:
    """{fichier : ses variables}, dans l'ordre du vocabulaire. Une variable que les règles d'un seul contrat
    emploient va dans le fichier de ce contrat ; le socle, celles que plusieurs emploient et celles qu'aucun
    n'emploie encore restent dans le commun (7.119)."""
    contrats = prolog.contrats_regles()
    emplois = {c: prolog.variables_employees(c) for c in contrats}
    fichiers: dict[str, dict] = {prolog.COMMUN: {}, **{c: {} for c in contrats}}
    for v, d in voc.items():
        qui = [c for c in contrats if v in emplois[c]]
        fichiers[qui[0] if len(qui) == 1 and v not in lecture.SOCLE else prolog.COMMUN][v] = d
    return fichiers


def ranger(voc: dict | None = None, dossier: Path | None = None) -> list[str]:
    """Écrit le vocabulaire rangé (`repartir`). Rend les variables qui ont changé de fichier."""
    dossier = dossier or prolog.VOCABULAIRE
    avant = {v: f.stem for f in prolog.fichiers_vocabulaire(dossier) if f.exists()
             for v in json.loads(f.read_text(encoding="utf-8"))["variables"]}
    voc = prolog.vocabulaire(dossier) if voc is None else voc
    deplacees = []
    for nom, variables in repartir(voc).items():
        deplacees += [f"{v} : {avant[v]} → {nom}" for v in variables if avant.get(v, nom) != nom]
        doc = {"_description": DESCRIPTIONS[nom == prolog.COMMUN].replace("{contrat}", nom), "variables": variables}
        (dossier / f"{nom}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                            newline="\n")
    return deplacees


def bilan(dossier: Path | None = None) -> dict:
    """Ce que le vocabulaire coûte à chaque contrat, calculé d'après les règles (7.140) : par contrat, les
    variables qu'il emploie, celles qu'il partage avec un autre et celles qu'il est seul à employer ; et, dans
    tout le vocabulaire, les faits de souscription (« source » : conditions particulières ; la déclaration
    ne les dit que parfois), les variables jamais lues dans une
    déclaration (« pour » : jamais, accessoire, extension) et celles qu'aucune règle n'emploie encore."""
    voc = prolog.vocabulaire(dossier)
    emplois = {c: prolog.variables_employees(c) & set(voc) for c in prolog.contrats_regles()}
    nb = {v: sum(v in e for e in emplois.values()) for v in voc}
    souscription = [v for v, d in voc.items() if d.get("source") == prolog.CONDITIONS_PARTICULIERES]
    non_lues = [v for v, d in voc.items() if d.get("pour") and set(d["pour"]) <= set(PSEUDO_EVENEMENTS)]
    propres = [v for v in voc if nb[v] == 1 and v not in lecture.SOCLE]
    return {"variables": len(voc),
            "contrats": {c: {"employees": len(e), "partagees": sum(nb[v] > 1 or v in lecture.SOCLE for v in e),
                             "propres": sum(nb[v] == 1 and v not in lecture.SOCLE for v in e)}
                         for c, e in emplois.items()},
            "propres": propres,
            "souscription": souscription,
            "non_lues": non_lues,
            "sans_regle": [v for v in voc if nb[v] == 0 and v not in lecture.SOCLE],
            "propres_lues_dans_la_declaration": [v for v in propres if v not in souscription and v not in non_lues]}


def fusionner_variables(ancienne: str, nouvelle: str, donnees: Path | None = None, dossier: Path | None = None,
              regles: Path | None = None) -> list[str]:
    """Deux variables qui posent la même question deviennent une seule (7.147) : `ancienne` disparaît, `nouvelle`
    reste, avec sa question et son aide inchangées (les contrats qui l'employaient déjà lisent la même chose).
    Renommée partout où elle sert : les règles de chaque contrat, le vocabulaire (« pour » réunis, « implique »),
    les faits idéaux des cas et les exemples de lecture. Puis le vocabulaire est rangé : employée par plusieurs
    contrats, la variable passe au commun. Rend ce qui a changé, ligne par ligne.

    Refusée si les deux variables n'ont pas les mêmes valeurs : ce n'est plus un doublon, c'est une refonte (un
    seuil de 80 km/h et un de 100 ne se fusionnent pas en renommant), qui demande de réécrire les règles."""
    import re
    dossier, regles = dossier or prolog.VOCABULAIRE, regles or prolog.DOSSIER
    voc = prolog.vocabulaire(dossier)
    for v in (ancienne, nouvelle):
        if v not in voc or v in lecture.SOCLE:
            raise ValueError(f"« {v} » n'est pas une variable de détail du vocabulaire.")
    if ancienne == nouvelle or sorted(voc[ancienne]["valeurs"]) != sorted(voc[nouvelle]["valeurs"]):
        raise ValueError(f"« {ancienne} » et « {nouvelle} » n'ont pas les mêmes valeurs : ce n'est pas un doublon, "
                         "les règles sont à réécrire.")
    mot, faits_changes = re.compile(rf"\b{re.escape(ancienne)}\b"), []
    for f in sorted(Path(regles).glob("*.pl")):
        if f == prolog.MOTEUR:
            continue
        texte = f.read_bytes().decode("utf-8")
        if mot.search(texte):
            f.write_bytes(mot.sub(nouvelle, texte).encode("utf-8"))     # octets : les fins de ligne ne bougent pas
            faits_changes.append(f"règles {f.stem} : {len(mot.findall(texte))} emploi(s) renommé(s)")
    # Les propositions sont la source des règles (« corrigible à la main ») : une proposition qui garderait l'ancien
    # nom ne pourrait plus être recontrôlée ni acceptée de nouveau (2.5 de D après la fusion du 22 nov., 7.153).
    cle, n_props = re.compile(rf'"{re.escape(ancienne)}"'), 0
    for f in sorted((Path(regles) / "propositions").rglob("*")):
        if f.suffix not in (".json", ".pl") or not f.is_file():
            continue
        texte = f.read_bytes().decode("utf-8")
        motif = cle if f.suffix == ".json" else mot
        if motif.search(texte):
            f.write_bytes(motif.sub(f'"{nouvelle}"' if f.suffix == ".json" else nouvelle, texte).encode("utf-8"))
            n_props += 1
    if n_props:
        faits_changes.append(f"propositions : {n_props} fichier(s) mis à jour")
    pour = list(voc[nouvelle].get("pour") or [])
    if pour or voc[ancienne].get("pour"):
        ajoutes = [e for e in (voc[ancienne].get("pour") or []) if e not in pour and e not in PSEUDO_EVENEMENTS]
        if ajoutes and pour and not set(pour) <= set(PSEUDO_EVENEMENTS):
            voc[nouvelle]["pour"] = pour + ajoutes
            faits_changes.append(f"{nouvelle} : lue aussi pour {', '.join(ajoutes)}")
    del voc[ancienne]
    for v, d in voc.items():
        for x, impliques in (d.get("implique") or {}).items():
            if ancienne in impliques:
                impliques[nouvelle] = impliques.pop(ancienne)
                faits_changes.append(f"{v} = {x} : implique {nouvelle}")
    fichiers = sorted((Path(regles) / "cas").rglob("*.jsonl"))
    if donnees is not None and (Path(donnees) / "v4" / "lecture" / "exemples.jsonl").exists():
        fichiers.append(Path(donnees) / "v4" / "lecture" / "exemples.jsonl")
    for f in fichiers:
        lignes, n = [], 0
        brut = f.read_bytes().decode("utf-8")
        fin = "\r\n" if "\r\n" in brut else "\n"
        for ligne in brut.split(fin):
            if f'"{ancienne}"' in ligne:
                d = json.loads(ligne)
                if isinstance(d.get("faits"), dict) and ancienne in d["faits"]:
                    valeur = d["faits"].pop(ancienne)
                    d["faits"].setdefault(nouvelle, valeur)
                    ligne, n = json.dumps(d, ensure_ascii=False), n + 1
            lignes.append(ligne)
        if n:
            f.write_bytes(fin.join(lignes).encode("utf-8"))
            faits_changes.append(f"{f.parent.name}/{f.name} : {n} cas")
    ranger(voc, dossier)
    return [f"{ancienne} → {nouvelle}", *faits_changes]


def mal_rangees(dossier: Path | None = None) -> list[str]:
    """Les variables qui ne sont pas dans le fichier que `repartir` leur donne (après des règles écrites à la main)."""
    dossier = dossier or prolog.VOCABULAIRE
    ou = {v: f.stem for f in prolog.fichiers_vocabulaire(dossier)
          for v in json.loads(f.read_text(encoding="utf-8"))["variables"]}
    return [f"{v} : dans {ou[v]}, attendue dans {nom}" for nom, variables in repartir(prolog.vocabulaire(dossier)).items()
            for v in variables if ou[v] != nom]


def _completer_variable(m: dict, v: str, valeurs: list[str], voc: dict, prop: dict, contrat_id: str | None,
                        ajouts: list[str]) -> None:
    """Une variable déjà connue reçoit ses valeurs nouvelles, avec leurs libellés, leur aide et leur parent, et les
    événements pour lesquels elle est désormais lue."""
    nouvelles = [x for x in valeurs if x not in voc[v]["valeurs"]]
    if v == "evenement" and nouvelles:
        # 7.180 : un fait lu pour tous les événements (« avez-vous signalé votre déménagement ? ») vaut
        # pour tous les sinistres, et sa réserve n'est jamais montrée. Avec un événement de plus, il ne
        # valait plus « pour tous » : la réserve serait revenue sur chaque réponse couverte. Un test l'a
        # rattrapé le jour où « voyage » est entré ; l'acceptation l'étend désormais elle-même.
        tous = set(voc[v]["valeurs"])
        for w, dw in voc.items():
            pour = dw.get("pour") or []
            if pour and tous <= set(pour):
                dw["pour"] = pour + [x for x in nouvelles if x not in pour]
                ajouts.append(f"{w} : vaut pour tous les sinistres, lue aussi pour {', '.join(nouvelles)}")
    voc[v]["valeurs"] += nouvelles
    # Une variable dont chaque contrat a ses noms (la formule) : les noms déclarés deviennent ceux de ce
    # contrat, y compris un nom qu'un autre porte déjà (« confort » chez C et chez D, 7.150).
    if contrat_id and voc[v].get("par_contrat") is not None:
        siens = voc[v]["par_contrat"].setdefault(contrat_id, [])
        ajouts += [f"{v} = {x} : nom de ce contrat" for x in valeurs if x not in siens and x not in nouvelles]
        siens += [x for x in valeurs if x not in siens]
    avant = list(voc[v].get("pour") or [])
    evs = evenements_par_variable(prop).get(v) or list(prop.get("evenements") or [])
    evs = [e for e in evs if e not in PSEUDO_EVENEMENTS]
    # « jamais » (7.90) : une option des conditions particulières, réserve d'exclusion partout ; qu'une garantie
    # l'emploie ne la rend pas lisible dans une déclaration (le Pack Jardin pour la tempête, 2.3 de D).
    if avant == [JAMAIS]:
        evs = []
    if avant and evs:
        voc[v]["pour"] = avant + [e for e in evs if e not in avant]
        ajouts += [f"{v} : lue aussi pour {e}" for e in evs if e not in avant]
    for x in nouvelles:
        if (m.get("libelles") or {}).get(x):
            voc[v].setdefault("libelles", {})[x] = str(m["libelles"][x])
        if (m.get("aide") or {}).get(x):
            voc[v].setdefault("aide", {})[x] = str(m["aide"][x])
        # Une valeur plus fine qu'une valeur existante doit y être rattachée : sans cela, un ordinateur lu
        # `appareil_informatique` n'est plus de l'« electronique » pour les règles déjà écrites (7.64).
        parent = (m.get("parent") or {}).get(x) if isinstance(m.get("parent"), dict) else m.get("parent")
        if parent and parent in voc[v]["valeurs"] and parent != x and voc[v].get("par_contrat") is None:
            voc[v].setdefault("parents", {})[x] = [parent]
    ajouts += [f"{v} = {x}" for x in nouvelles]


def _creer_variable(m: dict, v: str, valeurs: list[str], voc: dict, prop: dict, lieux: dict, ajouts: list[str]) -> None:
    """Une variable nouvelle entre au vocabulaire avec sa question, son libellé, son aide, et les événements (ou
    les lieux) où elle est lue."""
    # Le libellé (7.146) : le nom à montrer, proposé avec la variable ; sans lui, l'écran montrerait
    # l'identifiant, et le test des libellés du vocabulaire échoue : il reste à l'écrire à la main.
    libelle = str(m.get("libelle") or "").strip()
    voc[v] = ({"libelle": libelle} if libelle else {}) | {"valeurs": valeurs,
                                                         "question": m.get("question") or f"Préciser : {v}"}
    libelles = {str(k): str(x) for k, x in (m.get("libelles") or {}).items() if str(k) in valeurs and str(x).strip()}
    if libelles:
        voc[v]["libelles"] = libelles
    if not libelle:
        ajouts.append(f"! {v} : sans libellé ; à écrire dans le vocabulaire (« libelle »)")
    # Une variable nouvelle doit apprendre à être lue : sans aide, le premier banc Assureur B a lu « hôte »
    # comme « hôtel » (7.59). La rédaction propose l'aide, le relecteur l'accepte avec la variable.
    aide = {str(k): str(x) for k, x in (m.get("aide") or {}).items() if str(k) in valeurs}
    if aide:
        voc[v]["aide"] = aide
    # Sans « pour », la variable serait lue pour tous les sinistres (un dégât des eaux se verrait demander
    # la formule « Privilège ») : elle vaut pour les événements de la garantie qui l'a fait naître (7.56).
    evs = evenements_par_variable(prop).get(v) or list(prop.get("evenements") or [])
    if evs:
        voc[v]["pour"] = evs
    elif not prop.get("garanties") and v in reserve_seulement(prop):
        # Un article sans garantie (les biens assurés, les exclusions générales) n'a pas d'événement : sa
        # variable aurait été lue pour chaque sinistre. Quand elle ne sert qu'à des exclusions jamais
        # demandées (une option, un pack, une rixe), elle n'est pas lue : la réserve suffit (7.90).
        voc[v]["pour"] = [JAMAIS]
        ajouts.append(f"{v} : jamais lue (réserve d'une exclusion que l'assureur prouve)")
        ajouts.append(f"{v} ({', '.join(valeurs)}) : « {voc[v]['question']} »")
        return
    if lieux.get(v):
        voc[v]["seulement_si"] = {"lieu": lieux[v]}
    # 7.177 : ce que le relecteur a écrit dans la proposition est recopié. Un fait des conditions
    # particulières (« source ») n'est pas cherché dans la déclaration comme un autre ; une restriction de
    # lecture (« seulement_si ») écrite à la main l'emporte sur celle que le code déduit des lieux. Les deux
    # se rajoutaient dans le vocabulaire après chaque acceptation, et un oubli coûtait un essai.
    if m.get("source") == prolog.CONDITIONS_PARTICULIERES:
        voc[v]["source"] = prolog.CONDITIONS_PARTICULIERES
    restriction = m.get("seulement_si")
    if isinstance(restriction, dict) and restriction and all(
            k in voc and isinstance(x, list) and set(map(str, x)) <= set(voc[k]["valeurs"])
            for k, x in restriction.items()):
        voc[v]["seulement_si"] = {k: [str(i) for i in x] for k, x in restriction.items()}
    ajouts.append(f"{v} ({', '.join(valeurs)}) : « {voc[v]['question']} »")


def _lire_dans_les_extensions(prop: dict, voc: dict, nouvelles_variables: set, ajouts: list[str]) -> None:
    """Une variable d'extension n'est lue que quand la déclaration entame l'extension."""
    # Une variable d'extension (le séjour temporaire élargit le bâtiment) vaut pour toutes les garanties qui
    # emploient le concept, mais seulement quand la déclaration l'entame : elle est lue si le temps 1 a lu le
    # lieu que l'extension demande (« si »), pas pour chaque sinistre (7.70 : lue partout, elle allongeait la
    # lecture de tous). Une variable nouvelle, née de l'extension, n'est lue que là.
    for x in prop.get("extensions") or []:
        feuilles_x = feuilles(x.get("condition"))
        declencheurs = {}
        # Un lieu ou un bien sous un « non » n'entame pas l'extension : « sans les objets précieux » (1.5 de
        # l'assureur D) faisait lire le pays de chaque vol de bijoux (7.90).
        for v, val in feuilles_positives(x.get("condition")):
            if v in lecture.SOCLE:
                declencheurs.setdefault(v, [])
                if val not in declencheurs[v]:
                    declencheurs[v].append(val)
        for v, _ in feuilles_x:
            if v in lecture.SOCLE or v not in voc:
                continue
            if not declencheurs:
                # Sans lieu ni bien qui la déclenche (« déménagement depuis moins de 90 jours »), une variable née
                # de l'extension n'est pas lue d'emblée : sans « pour », elle l'était pour chaque sinistre (7.73).
                # L'extension, entamée par ses autres faits, la pose en question.
                if v in nouvelles_variables and voc[v].get("pour") != [EXTENSION]:
                    voc[v]["pour"] = [EXTENSION]
                    ajouts.append(f"{v} : lue seulement en question (extension de « {x.get('concept')} »)")
                continue
            si = voc[v].setdefault("si", {})
            for var, vals in declencheurs.items():
                si[var] = si.get(var, []) + [y for y in vals if y not in si.get(var, [])]
            if v in nouvelles_variables:
                voc[v]["pour"] = [EXTENSION]
            ajouts.append(f"{v} : lue aussi si " + " ; ".join(f"{var} = {'/'.join(vals)}" for var, vals in declencheurs.items())
                          + f" (extension de « {x.get('concept')} »)")


def accepter_vocabulaire(prop: dict, dossier: Path | None = None, contrat_id: str | None = None) -> list[str]:
    """Ajoute au vocabulaire les faits déclarés par le modèle, puis le range. Décision humaine : c'est la commande
    qu'on lance après avoir lu les questions proposées. Rend une ligne par ajout (« ! » : un fait refusé)."""
    dossier = dossier or prolog.VOCABULAIRE
    voc, ajouts = prolog.vocabulaire(dossier), []
    nouvelles_variables = {m.get("variable") for m in prop.get("vocabulaire_manquant", []) if m.get("variable") not in voc}
    lieux = lieux_par_variable(prop)
    for m in prop.get("vocabulaire_manquant", []):
        v, valeurs = m.get("variable"), [str(x) for x in m.get("valeurs", [])]
        if not (v and IDENT.match(v) and valeurs and all(IDENT.match(x) for x in valeurs)):
            # Refusée en clair : en silence, elle restait « à accepter » à chaque contrôle (6.1, « 22h_7h »).
            ajouts.append(f"! {v} refusée : nom ou valeur hors des identifiants permis (minuscule d'abord) : "
                          f"{', '.join(x for x in [v, *valeurs] if not (x and IDENT.match(x)))} — à renommer dans la proposition")
            continue
        if v in voc:
            _completer_variable(m, v, valeurs, voc, prop, contrat_id, ajouts)
        else:
            _creer_variable(m, v, valeurs, voc, prop, lieux, ajouts)
    ajouts += etendre_pour(prop, voc)
    _lire_dans_les_extensions(prop, voc, nouvelles_variables, ajouts)
    ajouts = list(dict.fromkeys(ajouts))  # une ligne par fait, pas une par extension qui l'emploie
    if ajouts:
        ranger(voc, dossier)
    return ajouts


ACCESSOIRE = "accessoire"      # « pour » d'une variable que seules des garanties accessoires emploient : pas lue
EXTENSION = "extension"        # « pour » d'une variable née d'une extension : lue seulement si son lieu est lu
JAMAIS = "jamais"              # « pour » d'une variable qui n'est jamais lue dans la déclaration (7.90)
# Ces « pour » ne sont pas des événements : ajoutés à une variable déjà lue pour un vol, ils n'y changent
# rien et brouillent le vocabulaire (« option_incendie : lue aussi pour accessoire », 7.73).
PSEUDO_EVENEMENTS = (ACCESSOIRE, EXTENSION, JAMAIS)


def reserve_seulement(prop: dict) -> set[str]:
    """Les variables qui n'apparaissent que dans des exclusions jamais demandées (« a_demander » faux)."""
    dans, ailleurs = set(), set()
    for x in exclusions(prop):
        (dans if not x.get("a_demander") else ailleurs).update(v for v, _ in feuilles(x.get("condition")))
    autres = [d.get("condition") for d in (prop.get("definitions") or []) + (prop.get("extensions") or [])]
    autres += [g.get(k) for g in prop.get("garanties") or [] for k in ("perimetre",)]
    for c in autres:
        ailleurs.update(v for v, _ in feuilles(c if isinstance(c, dict) else {"et": c} if isinstance(c, list) else None))
    return dans - ailleurs


def evenements_par_variable(prop: dict) -> dict[str, list[str]]:
    """Pour chaque variable employée, les événements des garanties qui l'emploient. Un article peut réunir des
    garanties d'événements différents (Assureur B 3.1.1 : incendie, heurt, vol, vandalisme…) : les flammes ne sont
    pas à lire pour un vol (7.65). Une exclusion commune vaut pour les événements de toutes les garanties."""
    defs = {d.get("concept"): d.get("condition") for d in prop.get("definitions", []) if d.get("concept")}

    tous = list(prop.get("evenements") or [])
    res: dict[str, list[str]] = {}

    def noter(c, evs):
        # Une variable posée dans un « et » ou un « si » qui nomme l'événement (« vol et laissé sans surveillance »)
        # ne se lit que pour cet événement, même si la garantie en couvre d'autres (6.1, 7.71).
        for v, evs_v, _ in occurrences(c, defs, evs):
            res.setdefault(v, [])
            res[v] += [e for e in evs_v if e not in res[v]]

    union = []
    for g in prop.get("garanties", []):
        evs = [x for c in g.get("perimetre", []) for v, x in feuilles(c) if v == "evenement"] or tous
        if g.get("accessoire"):
            # Une accessoire ne décide rien (7.68) : ses faits ne sont pas lus à chaque déclaration, ils allongeaient
            # la lecture de toutes (« malveillance », « RC locative » cherchées dans une simple perte, 7.70).
            evs = [ACCESSOIRE]
        union += [e for e in evs if e not in union]
        for c in g.get("perimetre", []):
            noter(c, evs)
        for cle in ("circonstances", "obligations", "exclusions"):
            for x in g.get(cle, []):
                noter(x.get("condition"), evs)
                if x.get("exception") is not None:
                    noter(x["exception"], evs)
    for x in prop.get("exclusions_communes") or []:
        noter(x.get("condition"), union or tous)
    return res


def occurrences(c, defs: dict, evs, lieux=None, vus=()):
    """(variable, événements, lieux) pour chaque fait employé par la condition : les événements et les lieux que
    le « et » ou le « si » qui l'entoure exige. `lieux` vaut None quand rien n'en exige."""
    if not isinstance(c, dict) or len(c) != 1:
        return []
    (cle, v), = c.items()
    if cle == "f":
        return [] if str(v[0]) in lecture.SOCLE else [(str(v[0]), list(evs), lieux)]
    if cle == "concept":
        return occurrences(defs[v], defs, evs, lieux, vus + (v,)) if v in defs and v not in vus else []

    def restreint(conds, evs, lieux):
        # Ce que les faits frères exigent : « événement = vol » dans le même « et » limite la lecture au vol,
        # « lieu = cave » la limite à la cave. Sans exigence, événements et lieux restent ceux reçus.
        dits = [x["f"] for x in conds if isinstance(x, dict) and isinstance(x.get("f"), list) and len(x["f"]) == 2]
        e = [x for _, x in (d for d in dits if d[0] == "evenement")]
        l = [x for _, x in (d for d in dits if d[0] == "lieu")]
        evs = [x for x in evs if x in e] or (list(evs) if not e else e)
        if l:
            lieux = sorted(set(l) & set(lieux)) if lieux is not None else sorted(set(l))
        return evs, lieux

    if cle == "et":
        evs2, lieux2 = restreint(v, evs, lieux)
        return [o for x in v for o in occurrences(x, defs, evs2, lieux2, vus)]
    if cle == "si":
        # « si A alors B » : A se lit partout où la règle se lit, B seulement là où A peut être vrai.
        evs2, lieux2 = restreint([v[0]] + (v[0].get("et", []) if isinstance(v[0], dict) else []), evs, lieux)
        return occurrences(v[0], defs, evs, lieux, vus) + occurrences(v[1], defs, evs2, lieux2, vus)
    if cle == "ou":
        return [o for x in v for o in occurrences(x, defs, evs, lieux, vus)]
    if cle == "non":
        return occurrences(v, defs, evs, lieux, vus)
    return []


def lieux_par_variable(prop: dict) -> dict[str, list[str]]:
    """Les variables que la proposition n'emploie que dans un lieu donné (« véhicule sur la voie publique,
    habitacle fermé ») : elles ne se lisent que si le lieu lu est celui-là (7.71). Une seule occurrence sans lieu
    exigé, et la variable se lit partout."""
    defs = {d.get("concept"): d.get("condition") for d in prop.get("definitions", []) if d.get("concept")}
    vus: dict[str, set | None] = {}
    conds = [c for g in prop.get("garanties", []) for c in g.get("perimetre", [])]
    conds += [x.get(k) for g in prop.get("garanties", []) for cle in ("circonstances", "obligations", "exclusions")
              for x in g.get(cle, []) for k in ("condition", "exception") if x.get(k) is not None]
    conds += [x.get("condition") for x in prop.get("exclusions_communes") or []]
    for c in conds:
        for v, _, lieux in occurrences(c, defs, []):
            if lieux is None:
                vus[v] = None
            elif v not in vus:
                vus[v] = set(lieux)
            elif vus[v] is not None:
                vus[v] |= set(lieux)
    return {v: sorted(l) for v, l in vus.items() if l}


def etendre_pour(prop: dict, voc: dict) -> list[str]:
    """Une variable existante que la proposition emploie doit être lue pour les événements des garanties qui
    l'emploient : `prevention_gel`, lue pour les dégâts des eaux, sert aussi au mazout (2.8). Sans cela, la
    lecture restreinte aux événements (7.56) ne la chercherait jamais dans une déclaration de mazout (7.63)."""
    ajouts = []
    for v, evenements in sorted(evenements_par_variable(prop).items()):
        d = voc.get(v)
        if not d or not d.get("pour") or not evenements or d["pour"] == [JAMAIS]:
            continue
        manquants = [e for e in evenements if e not in d["pour"] and e not in PSEUDO_EVENEMENTS]
        if manquants:
            d["pour"] = d["pour"] + manquants
            ajouts.append(f"{v} : lue aussi pour {', '.join(manquants)}")
    return ajouts
