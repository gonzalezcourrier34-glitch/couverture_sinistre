"""Le sens des garanties : trouver par embeddings les garanties qu'une déclaration touche (DEMARCHE 7.270).

Aujourd'hui, Mistral Large lit la table des matières et désigne les chapitres à relire : un appel de plus, plus
lent, et qui ne désigne pas les mêmes chapitres d'une fois à l'autre (92 clauses au dossier une fois, 290 l'autre,
7.221). Ici, chaque garantie du contrat a un vecteur (mistral-embed), calculé une fois à l'ingestion ; la déclaration
a le sien, et les garanties les plus proches sont désignées. Même déclaration, mêmes garanties.

Ce n'est pas le RAG simple écarté au début (§ 2) : on ne cherche pas des morceaux de texte qui ressemblent à la
question, on choisit des garanties ; leurs exclusions, leurs renvois et les exclusions générales arrivent ensuite
par la structure (`attendu`, les clauses attendues), qu'elles ressemblent à la déclaration ou non. L'embedding
trouve ; il ne décide jamais.

Trois textes possibles pour une garantie, mesurés l'un contre l'autre (`VARIANTES`) :
- « titres » : son chemin dans le contrat (« 2 Les garanties de base › 2.7 Dégâts causés par l'eau ») ;
- « debut » : le chemin et les premiers mots de sa clause de garantie, comme la table des matières de Large ;
- « texte » : le chemin et le texte de toutes ses clauses propres, coupé à `MOTS_TEXTE` mots.

Et deux variantes à plusieurs vecteurs (7.274, `PHRASES`) : chaque phrase des clauses d'une garantie a son
vecteur, et la garantie prend le score de sa phrase la plus proche de la déclaration. « Fuite sous l'évier » ne
ressemble pas au titre « Venues d'eau et gel », mais à la phrase « les fuites, ruptures ou débordements des
conduites » ; un seul vecteur pour tout le texte (« texte ») la noyait dans les franchises et les plafonds.
- « phrases_garantie » : les phrases des clauses de garantie seulement (« nous garantissons… ») ;
- « phrases » : toutes les phrases, exclusions et conditions comprises.

Rien n'est encore branché dans l'analyse : d'abord la mesure (`couverture sens --mesurer`), gratuite ou presque.
"""

from __future__ import annotations

import hashlib
import json
import math
import operator
import os
import re
import sqlite3
import threading
from array import array
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ..sqlite import ouvrir
from ..models import Clause, TypeClause
from . import attendu, dossier

MODELE = "mistral-embed"
VARIANTES = ("titres", "debut", "texte")
PHRASES = ("phrases_garantie", "phrases")
MOTS_MIN_PHRASE = 4          # en dessous, ce n'est pas une phrase (« 2.4 », « Exemple : »)
MOTS_MAX_PHRASE = 120
MOTS_DEBUT = dossier.MOTS_DU_DEBUT
MOTS_TEXTE = 1500           # sous la limite de mistral-embed (8 192 tokens), avec de la marge
PRIX_PAR_MILLION = 0.10     # mistral-embed, en dollars par million de tokens (tarif public, à vérifier sur la facture)

SCHEMA = """
CREATE TABLE IF NOT EXISTS sens (
    contrat_id TEXT, repere TEXT, variante TEXT, modele TEXT, empreinte TEXT, texte TEXT, vecteur BLOB,
    PRIMARY KEY (contrat_id, repere, variante, modele)
);
CREATE TABLE IF NOT EXISTS sens_phrases (
    contrat_id TEXT, empreinte TEXT, modele TEXT, texte TEXT, vecteur BLOB,
    PRIMARY KEY (contrat_id, empreinte, modele)
);
"""


# --- Les textes des garanties -------------------------------------------------------------------------------------

def _propres(g: attendu.Garantie, clauses: list[Clause]) -> list[Clause]:
    """Les clauses rangées sous la garantie, dans l'ordre du contrat."""
    n = len(g.chemin)
    return [c for c in clauses if tuple(c.chemin[:n]) == g.chemin]


def texte(g: attendu.Garantie, clauses: list[Clause], variante: str) -> str:
    """Le texte d'une garantie qu'on transforme en vecteur, selon la variante."""
    tete = " › ".join(g.chemin)
    if variante == "titres":
        return tete
    propres = _propres(g, clauses)
    if variante == "debut":
        c = next((c for c in propres if c.type == TypeClause.GARANTIE), propres[0] if propres else None)
        return tete if c is None else f"{tete} — {' '.join(c.texte.split()[:MOTS_DEBUT])}"
    if variante == "texte":
        mots = " ".join(c.texte for c in propres).split()[:MOTS_TEXTE]
        return f"{tete}\n{' '.join(mots)}"
    raise ValueError(f"variante inconnue : {variante}")


def empreinte(t: str, modele: str) -> str:
    """Si le texte ou le modèle changent, l'empreinte change et le vecteur est recalculé."""
    return hashlib.sha256(json.dumps([t, modele], ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# --- Les vecteurs -------------------------------------------------------------------------------------------------

class Embeddings:
    """mistral-embed, avec le compte des tokens envoyés (pour dire ce que la mesure a coûté)."""

    URL = "https://api.mistral.ai/v1"

    def __init__(self, modele: str = MODELE, cle_api: str | None = None, lot: int = 32, timeout: int = 120):
        self.modele, self.lot, self.timeout = modele, lot, timeout
        self.url = os.environ.get("MISTRAL_URL", self.URL).rstrip("/")
        self.cle_api = cle_api or os.environ["MISTRAL_API_KEY"]
        self.tokens = 0

    def __call__(self, textes: list[str]) -> list[list[float]]:
        from ..llm import _poster

        sortie = []
        for i in range(0, len(textes), self.lot):
            r = _poster(f"{self.url}/embeddings", {"model": self.modele, "input": textes[i:i + self.lot]},
                        {"authorization": f"Bearer {self.cle_api}"}, self.timeout)
            self.tokens += (r.get("usage") or {}).get("prompt_tokens") or 0
            sortie += [d["embedding"] for d in sorted(r["data"], key=lambda d: d["index"])]
        return sortie

    def dollars(self) -> float:
        return self.tokens * PRIX_PAR_MILLION / 1e6


@contextmanager
def _cx(chemin_base: str | Path) -> Iterator[sqlite3.Connection]:
    """La base, sa table créée au besoin ; la connexion est fermée à la sortie du bloc (erreur n° 60)."""
    with ouvrir(chemin_base) as cx:
        cx.executescript(SCHEMA)
        yield cx


def indexer(base, contrat_id: str, embed, variantes=VARIANTES, modele: str = MODELE) -> dict:
    """Calcule les vecteurs des garanties d'un contrat, pour chaque variante : seulement les nouveaux ou les changés
    (empreinte), et retire ceux des garanties qui n'existent plus. Rend le compte."""
    clauses = base.clauses(contrat_id)
    garanties = attendu.garanties(base, contrat_id)
    if not garanties:
        attendu.enregistrer(base, contrat_id)
        garanties = attendu.garanties(base, contrat_id)
    voulus = {(g.repere, v): texte(g, clauses, v) for g in garanties for v in variantes}
    with _cx(base.chemin) as cx:
        connus = {(r, v): e for r, v, e in cx.execute(
            "SELECT repere, variante, empreinte FROM sens WHERE contrat_id = ? AND modele = ?", (contrat_id, modele))}
        a_faire = [k for k, t in voulus.items() if connus.get(k) != empreinte(t, modele)]
        vecteurs = embed([voulus[k] for k in a_faire]) if a_faire else []
        for (r, v), vec in zip(a_faire, vecteurs, strict=True):
            t = voulus[(r, v)]
            cx.execute("INSERT OR REPLACE INTO sens VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (contrat_id, r, v, modele, empreinte(t, modele), t, array("f", vec).tobytes()))
        retires = [k for k in connus if k[1] in variantes and k not in voulus]
        cx.executemany("DELETE FROM sens WHERE contrat_id = ? AND repere = ? AND variante = ? AND modele = ?",
                       [(contrat_id, r, v, modele) for r, v in retires])
    return {"garanties": len(garanties), "calcules": len(a_faire), "retires": len(retires)}


def charger(base, contrat_id: str, variante: str, modele: str = MODELE) -> dict[str, list[float]]:
    """Les vecteurs d'une variante, par repère de garantie."""
    with _cx(base.chemin) as cx:
        lignes = cx.execute("SELECT repere, vecteur FROM sens WHERE contrat_id = ? AND variante = ? AND modele = ?",
                            (contrat_id, variante, modele)).fetchall()
    return {r: array("f", v).tolist() for r, v in lignes}


# --- Les phrases (plusieurs vecteurs par garantie) ------------------------------------------------------------------

COUPURE = re.compile(r"(?<=[.;!?])\s+|\n+|\s+[-–•]\s+|(?<=:)\s+(?=[A-ZÀ-Ý])")


def phrases(texte: str) -> list[str]:
    """Les phrases d'une clause : coupées aux points, aux retours à la ligne et aux tirets d'énumération ; les trop
    courtes écartées, les trop longues coupées."""
    sortie = []
    for p in COUPURE.split(texte):
        mots = p.strip().lstrip("-–•").split()
        if len(mots) >= MOTS_MIN_PHRASE:
            sortie.append(" ".join(mots[:MOTS_MAX_PHRASE]))
    return sortie


def proprietaire(garanties: list[attendu.Garantie], clause: Clause) -> str | None:
    """La garantie la plus précise qui contient la clause : un chapeau (« 2 Les garanties de base ») ne prend pas
    les phrases de ses sous-garanties, sinon il serait toujours en tête."""
    meilleur = None
    for g in garanties:
        n = len(g.chemin)
        if tuple(clause.chemin[:n]) == g.chemin and (meilleur is None or n > len(meilleur.chemin)):
            meilleur = g
    return meilleur.repere if meilleur else None


def textes_des_phrases(base, contrat_id: str, variante: str) -> dict[str, list[str]]:
    """Par garantie, les textes à transformer en vecteurs : chaque phrase précédée du titre de la garantie (et de sa
    section, si elle en a une à elle), pour qu'une phrase comme « du refoulement des égouts » sache de quoi elle
    parle : « Article 2.4 Venues d'eau et gel › Ce que nous garantissons : du refoulement des égouts »."""
    if variante not in PHRASES:
        raise ValueError(f"variante inconnue : {variante}")
    garanties = attendu.garanties(base, contrat_id)
    par_repere = {g.repere: g for g in garanties}
    sortie: dict[str, list[str]] = {g.repere: [] for g in garanties}
    for c in base.clauses(contrat_id):
        if variante == "phrases_garantie" and c.type != TypeClause.GARANTIE:
            continue
        r = proprietaire(garanties, c)
        if r is None:
            continue
        sortie[r] += phrases_de_clause(c, par_repere[r])
    return sortie


def phrases_de_clause(c: Clause, g: attendu.Garantie) -> list[str]:
    """Les phrases d'une clause, chacune précédée du titre de sa garantie (et de sa section)."""
    titre = " › ".join(dict.fromkeys([g.chemin[-1], *c.chemin[len(g.chemin):]])) if g.chemin else ""
    return [f"{titre} : {p}" for p in phrases(c.texte)]


# --- La même clause d'un contrat à l'autre (7.286) ----------------------------------------------------------------

def vecteurs_des_clauses(base, contrat_id: str, modele: str = MODELE) -> dict[str, list[float]]:
    """Un vecteur par clause : la moyenne (normée) des vecteurs de ses phrases, déjà calculés pour la désignation
    (`indexer_phrases`). Aucun appel : seules les clauses rangées sous une garantie ont des phrases."""
    garanties = attendu.garanties(base, contrat_id)
    with _cx(base.chemin) as cx:
        vecteurs = {e: array("f", v).tolist() for e, v in cx.execute(
            "SELECT empreinte, vecteur FROM sens_phrases WHERE contrat_id = ? AND modele = ?", (contrat_id, modele))}
    par_repere = {g.repere: g for g in garanties}
    sortie = {}
    for c in base.clauses(contrat_id):
        r = proprietaire(garanties, c)
        if r is None:
            continue
        vs = [normer(vecteurs[e]) for e in (empreinte(t, modele) for t in phrases_de_clause(c, par_repere[r]))
              if e in vecteurs]
        if vs:
            sortie[c.id] = normer([sum(x) / len(vs) for x in zip(*vs, strict=True)])
    return sortie


def correspondances(source: dict[str, list[float]], cible: dict[str, list[float]], n: int = 3,
                    clauses: list[str] | None = None) -> dict[str, list[tuple[str, float]]]:
    """Pour chaque clause de la source (ou celles demandées), les n clauses de la cible les plus proches, avec leur
    score. Une proposition à relire : deux clauses proches peuvent différer d'un délai, d'un montant, d'une condition."""
    ids = [c for c in (clauses or list(source)) if c in source]
    cibles = list(cible.items())
    return {c: sorted(((k, sum(map(operator.mul, source[c], v))) for k, v in cibles), key=lambda x: -x[1])[:n]
            for c in ids}


def indexer_phrases(base, contrat_id: str, embed, modele: str = MODELE) -> dict:
    """Les vecteurs des phrases d'un contrat (toutes variantes) : une phrase n'est calculée qu'une fois."""
    voulus = {empreinte(t, modele): t for v in PHRASES
              for ts in textes_des_phrases(base, contrat_id, v).values() for t in ts}
    with _cx(base.chemin) as cx:
        connus = {e for (e,) in cx.execute(
            "SELECT empreinte FROM sens_phrases WHERE contrat_id = ? AND modele = ?", (contrat_id, modele))}
        a_faire = [e for e in voulus if e not in connus]
        vecteurs = embed([voulus[e] for e in a_faire]) if a_faire else []
        cx.executemany("INSERT OR REPLACE INTO sens_phrases VALUES (?, ?, ?, ?, ?)",
                       [(contrat_id, e, modele, voulus[e], array("f", v).tobytes())
                        for e, v in zip(a_faire, vecteurs, strict=True)])
        retires = connus - set(voulus)
        cx.executemany("DELETE FROM sens_phrases WHERE contrat_id = ? AND empreinte = ? AND modele = ?",
                       [(contrat_id, e, modele) for e in retires])
    return {"phrases": len(voulus), "calcules": len(a_faire), "retires": len(retires)}


def charger_phrases(base, contrat_id: str, variante: str, modele: str = MODELE) -> dict[str, list[list[float]]]:
    """Par garantie, les vecteurs (normés) de ses phrases."""
    with _cx(base.chemin) as cx:
        vecteurs = {e: array("f", v).tolist() for e, v in cx.execute(
            "SELECT empreinte, vecteur FROM sens_phrases WHERE contrat_id = ? AND modele = ?", (contrat_id, modele))}
    sortie = {}
    for r, ts in textes_des_phrases(base, contrat_id, variante).items():
        vs = [normer(vecteurs[e]) for e in (empreinte(t, modele) for t in ts) if e in vecteurs]
        if vs:
            sortie[r] = vs
    return sortie


def normer(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v] if n else v


def classer_phrases(requete: list[float], index: dict[str, list[list[float]]]) -> list[tuple[str, float]]:
    """Les garanties, de la plus proche à la plus lointaine : chacune avec le score de sa meilleure phrase."""
    q = normer(requete)
    scores = ((r, max(sum(map(operator.mul, q, v)) for v in vs)) for r, vs in index.items())
    return sorted(scores, key=lambda x: -x[1])


# --- Le choix -----------------------------------------------------------------------------------------------------

def cosinus(a: list[float], b: list[float]) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / (na * nb) if na and nb else 0.0


def classer(requete: list[float], index: dict[str, list[float]]) -> list[tuple[str, float]]:
    """Les garanties, de la plus proche à la plus lointaine, avec leur score."""
    return sorted(((r, cosinus(requete, v)) for r, v in index.items()), key=lambda x: -x[1])


@dataclass(frozen=True)
class Reglage:
    """Comment garder les garanties du classement : les `k` premières, et parmi elles celles dont le score est à
    moins de `ecart` du meilleur (None : pas d'écart, les k premières)."""

    k: int
    ecart: float | None = None

    def nom(self) -> str:
        return f"k={self.k}" + (f", écart {self.ecart:g}" if self.ecart is not None else "")

    def garder(self, classement: list[tuple[str, float]]) -> list[str]:
        if not classement:
            return []
        meilleur = classement[0][1]
        return [r for r, s in classement[:self.k] if self.ecart is None or s >= meilleur - self.ecart]


# --- Pour la mesure : les garanties que l'annotation attend ---------------------------------------------------------

NUMERO = re.compile(r"^\s*(?:article\s+)?(\d+(?:\.\d+)*|titre\s+[ivxlc]+)\b", re.IGNORECASE)


def numero(titre: str) -> str | None:
    """Le numéro d'un titre (« 2.7 », « Article 2.4 … » → « 2.4 », « Titre IX … » → « titre ix »), ou rien."""
    m = NUMERO.match(titre)
    return m.group(1).lower() if m else None


def garantie_de(reference: str, garanties: list[attendu.Garantie]) -> str | None:
    """La garantie qui contient un article cité par l'annotation (« 3.1.4.2.13 » → la garantie 3.1.4) : celle dont le
    numéro est le plus long préfixe de la référence. Rien pour ce qui n'est sous aucune garantie (les exclusions
    générales, le lexique, « que faire en cas de sinistre ») : la structure l'apporte, ou pas, quelle que soit la
    désignation ; la mesure le compte à part."""
    ref = reference.lower().strip()
    meilleur: tuple[str, str] | None = None
    for g in garanties:
        n = next((x for x in map(numero, reversed(g.chemin)) if x), None)
        if n and (ref == n or ref.startswith(n + ".") or ref.startswith(n + "-")):
            if meilleur is None or len(n) > len(meilleur[0]):
                meilleur = (n, g.repere)
    return meilleur[1] if meilleur else None


def taille_du_dossier(base, contrat_id: str, reperes: list[str]) -> int:
    """Le nombre de clauses attendues des garanties choisies : ce qu'on enverrait au jugement (sans le lexique)."""
    return len({a.clause_id for r in dict.fromkeys(reperes) for a in attendu.attendues(base, contrat_id, r)})


# --- La désignation par le sens (7.280) ---------------------------------------------------------------------------

COMMUNS = Path(__file__).resolve().parents[3] / "config" / "chapitres_communs.json"
VARIANTE_DESIGNATION = "phrases_garantie"   # choisies sur « sept » avant la mesure de bout en bout (7.280)
K_DESIGNATION = 15


def communs(contrat_id: str, fichier: Path = COMMUNS) -> list[str]:
    """Les chapitres communs d'un contrat (7.272), relus et rangés dans `config/chapitres_communs.json` : ceux qui
    comptent pour tout sinistre et ne ressemblent à aucune déclaration. Rien si le contrat n'en a pas encore."""
    if not fichier.exists():
        return []
    return list((json.loads(fichier.read_text(encoding="utf-8")).get("contrats") or {}).get(contrat_id, {})
                .get("chapitres") or [])


class Designateur:
    """Désigne les garanties d'une déclaration sans modèle : les chapitres communs, puis les k garanties dont une
    phrase ressemble le plus à la déclaration. Un appel à mistral-embed (le vecteur de la déclaration) ; les vecteurs
    des phrases sont lus une fois par contrat. Même déclaration, mêmes garanties."""

    def __init__(self, base, contrat_id: str, embed=None, variante: str = VARIANTE_DESIGNATION,
                 k: int = K_DESIGNATION, fixes: list[str] | None = None):
        self.base, self.contrat_id, self.variante, self.k = base, contrat_id, variante, k
        self.embed = embed or Embeddings()
        self.fixes = list(communs(contrat_id) if fixes is None else fixes)
        self._index: dict[str, list[list[float]]] | None = None
        self._verrou = threading.Lock()               # `juger` lit plusieurs déclarations à la fois

    def index(self) -> dict[str, list[list[float]]]:
        with self._verrou:
            if self._index is None:
                self._index = charger_phrases(self.base, self.contrat_id, self.variante)
            if not self._index:
                raise RuntimeError(f"pas de vecteurs de phrases pour {self.contrat_id} : `couverture sens --indexer`")
        return self._index

    def __call__(self, declaration: str) -> list[str]:
        classement = classer_phrases(self.embed([declaration])[0], self.index())
        autres = [x for x in classement if x[0] not in self.fixes]
        retenues = autres[:self.k]
        return self.fixes + [r for r, _ in retenues]
