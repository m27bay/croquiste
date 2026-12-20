"""Hook PreToolUse du plugin Claude Code : refuse qu'une maquette soit écrite à la main.

Lit le JSON du hook sur stdin. Refuse un Write/Edit dans croquiste/maquettes/, ou d'un
.html/.htm/.svg dont le chemin parle de maquette, mockup ou wireframe. Sinon ne dit rien.
"""

import json
import re
import sys

MOTS = ("maquette", "mockup", "wireframe")
EXTENSIONS = (".html", ".htm", ".svg")
RAISON = (
    "Maquette : utiliser l'outil render de croquiste (écrit croquiste/maquettes/<nom>.html), "
    "jamais à la main. Pour modifier : relire le bloc #croquis, changer les appels, relancer render."
)


def refuse(chemin: str) -> bool:
    segments = [s for s in re.split(r"[\\/]+", chemin.lower()) if s]
    for a, b in zip(segments, segments[1:]):
        if a == "croquiste" and b == "maquettes":
            return True
    if not segments or not segments[-1].endswith(EXTENSIONS):
        return False
    return any(mot in s for s in segments for mot in MOTS)


def main():
    try:
        chemin = json.load(sys.stdin)["tool_input"]["file_path"]
    except (ValueError, KeyError, TypeError):
        return  # entrée illisible : ne jamais bloquer tous les Write
    if isinstance(chemin, str) and refuse(chemin):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": RAISON,
        }}))  # ASCII échappé : stdout Windows n'est pas forcément en UTF-8
