"""L'avocat du diable (DEMARCHE 7.257) : une passe de plus, seulement quand la réponse est « couvert ».

Sur le jeu « sept », les couverts à tort ne venaient pas d'un moteur qui hésite : la lecture des clauses disait
« couvert », la chaîne de règles aussi, et la contresignature n'avait rien à objecter. Les deux moteurs ratent alors la
même exclusion. Un vote entre eux n'y peut rien ; il faut une lecture dont la seule mission est de chercher une raison
de refuser.

Le modèle relit les clauses des garanties qui couvrent (leurs exclusions, leurs conditions, les exclusions générales,
les définitions) avec cette mission. Chaque raison qu'il donne passe par les mêmes contrôles que les jugements
(`jugement.controler`) : la phrase du contrat et, pour une exclusion établie, celle de la déclaration, recopiées mot pour
mot. Une raison qui tient fait passer la réponse de « couvert » à « à préciser », avec la question qui lèverait le
doute ; jamais à « non couvert » : l'avocat peut retirer une promesse, pas refuser à la place du jugement.

La contre-vérification (7.283) : seules retirent le « couvert » les raisons qui citent la déclaration, mot pour mot —
une exclusion qu'elle établit, ou une situation qu'elle évoque (« le tuyau qui passe sous la pelouse » pour
l'exclusion des canalisations enterrées). Un soupçon que rien dans la déclaration n'appelle reste un point à
confirmer, affiché à côté du « couvert » (7.258 : ces soupçons coûtaient la moitié des « couvert » justes).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..llm import LLM, completer_avec_schema, extraire_json
from ..models import Clause
from ..texte import normaliser
from . import jugement

SYSTEME_AVOCAT = """Tu es l'avocat du diable d'un service sinistres. Une première lecture des conditions générales conclut que le sinistre déclaré est couvert. Ta seule mission : chercher, parmi les clauses ci-dessous, ce qui empêcherait de le couvrir. Tu ne dis pas que le sinistre est couvert ; si rien ne s'y oppose, tu ne rends aucune raison.

Ce qui peut empêcher la couverture :
- une exclusion dont la déclaration établit le fait, ou l'évoque sans l'établir ;
- une condition de la garantie (un lieu, un moyen de protection, une durée, un délai, une qualité du bien ou de la personne) que la déclaration ne montre pas remplie ;
- un bien, une personne ou un dommage que la garantie n'assure pas, ou qu'elle n'assure que par une option, un pack ou une formule ;
- une autre garantie du contrat, plus précise, qui vise ce dommage et pose ses propres conditions.

Pour chaque raison, un effet :
- "exclut" : la déclaration établit le fait qui empêche la couverture ; recopie mot pour mot, dans "extrait_declaration", le passage qui l'établit ;
- "a_verifier" : la déclaration évoque la situation sans dire le fait qui tranche ; recopie mot pour mot, dans "extrait_declaration", le passage qui l'évoque, et donne la question à poser à l'assuré, une seule question sur un seul fait. Sans passage de la déclaration qui évoque la situation, ce n'est pas une raison.

Règles :
- Une exclusion que rien dans la déclaration n'évoque n'est pas une raison : on ne demande pas à l'assuré s'il a fait exprès ou s'il y avait une guerre quand rien ne le suggère.
- Une exclusion qui vise les biens assurés (leur usure, leur entretien) ne joue pas pour le bien d'un autre (l'installation d'un voisin, une conduite de l'immeuble).
- Les définitions (clauses « à lire, sans jugement ») fixent le sens des mots.
- "extrait_contrat" est la phrase de la clause qui fonde la raison, recopiée mot pour mot (au plus 40 mots). Juge chaque clause sous l'identifiant écrit entre crochets.

Réponds uniquement par un objet JSON : {"raisons": [{"clause": "2.7-b", "effet": "a_verifier", "extrait_contrat": "…", "extrait_declaration": "", "question": "…", "motif": "une phrase courte"}]}. Aucune raison : {"raisons": []}."""

SCHEMA_AVOCAT = {
    "type": "object", "additionalProperties": False, "required": ["raisons"],
    "properties": {"raisons": {"type": "array", "items": {
        "type": "object", "required": ["clause", "effet", "extrait_contrat"],
        "properties": {"clause": {"type": "string"}, "effet": {"type": "string", "enum": ["exclut", "a_verifier"]},
                       "extrait_contrat": {"type": "string"}, "extrait_declaration": {"type": "string"},
                       "question": {"type": "string"}, "motif": {"type": "string"}}}}}}


@dataclass
class Plaidoirie:
    """Ce que l'avocat a trouvé : les raisons qui tiennent (citations vérifiées), et celles écartées par les contrôles."""

    raisons: list[jugement.Jugement] = field(default_factory=list)
    defauts: list[str] = field(default_factory=list)

    @property
    def questions(self) -> list[str]:
        return [question(r) for r in self.raisons]


def question(r: jugement.Jugement) -> str:
    """La question qui lèverait le doute : celle du modèle, ou, pour une exclusion établie, la confirmation de
    l'exclusion citée."""
    if r.question.strip():
        return r.question.strip()
    return f"L'exclusion de l'art. {r.clause_id} s'applique-t-elle à ce sinistre : « {r.extrait_contrat.strip()} » ?"


def message(pieces: list[Clause], a_relire: set[str], declaration: str, couvrent: list[jugement.Jugement]) -> str:
    """Les clauses, marquées « à relire » ou « à lire, sans jugement » (les définitions), puis la garantie que la
    première lecture a trouvée, puis la déclaration."""
    blocs = []
    for c in pieces:
        mention = "à relire" if c.id in a_relire else "à lire, sans jugement"
        blocs.append(f"[{c.id}] ({mention}) {' > '.join(c.chemin)}\n{c.texte}")
    trouvees = "\n".join(f"- [{j.clause_id}] « {j.extrait_contrat} »" for j in couvrent) or "- (non précisée)"
    return ("## Clauses\n" + "\n\n".join(blocs) + f"\n\n## Ce que la première lecture a trouvé pour couvrir\n{trouvees}"
            f"\n\n## Déclaration\n{declaration}")


def plaider(llm: LLM, pieces: list[Clause], a_relire: set[str], declaration: str,
            couvrent: list[jugement.Jugement]) -> Plaidoirie:
    """Un appel au modèle, puis les contrôles de citation. Une raison sur une clause qui n'est pas à relire est
    écartée comme hors du dossier."""
    if not a_relire:
        return Plaidoirie()
    reponse = extraire_json(completer_avec_schema(llm, SYSTEME_AVOCAT, message(pieces, a_relire, declaration, couvrent),
                                                  SCHEMA_AVOCAT))
    rendus = jugement.depuis_reponse({"jugements": [r for r in reponse.get("raisons") or []
                                                    if isinstance(r, dict) and r.get("effet") in ("exclut", "a_verifier")]})
    relues = [c for c in pieces if c.id in a_relire]
    gardes, defauts = jugement.controler(rendus, relues, declaration)
    return Plaidoirie([r for r in gardes if r.effet in ("exclut", "a_verifier")], defauts)


def citees(plaidoirie: Plaidoirie, declaration: str) -> list[jugement.Jugement]:
    """Les raisons qui s'appuient sur la déclaration : un passage cité, retrouvé mot pour mot (7.283)."""
    d = normaliser(declaration)
    return [r for r in plaidoirie.raisons
            if r.extrait_declaration.strip() and jugement._dans_la_declaration(r.extrait_declaration, d)]
