"""Hook Claude Code (PostToolUse, Edit|Write) : `ruff` sur le fichier Python que Claude vient de modifier.

Même version que la CI (`uvx ruff@0.16.9 check`), mêmes exclusions (`pyproject.toml`, appliquées aussi à un fichier
nommé grâce à `--force-exclude`). Les autres fichiers sont ignorés. Si `ruff` trouve une erreur : sortie 2 et les
erreurs sur stderr ; Claude Code les renvoie à Claude, qui doit les corriger avant de montrer son travail.
Ne lit que le chemin du fichier dans l'événement ; ne modifie rien.
"""

import json
import subprocess
import sys
from pathlib import Path

RUFF = ["uvx", "ruff@0.16.9", "check", "--force-exclude", "--no-fix", "--output-format", "concise"]
PROJET = Path(__file__).resolve().parents[2]


def main() -> int:
    sys.stderr.reconfigure(encoding="utf-8")   # sous Windows, la console n'est pas en UTF-8 par défaut
    try:
        evenement = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    chemin = (evenement.get("tool_input") or {}).get("file_path") or ""
    if not chemin.endswith(".py"):
        return 0
    try:
        r = subprocess.run([*RUFF, chemin], cwd=PROJET, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"hook ruff : impossible de lancer ruff ({e})", file=sys.stderr)
        return 2
    if r.returncode == 0:
        return 0
    sortie = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
    print(f"ruff a trouvé des erreurs dans {chemin} ; les corriger avant de montrer le travail :\n{sortie}",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
