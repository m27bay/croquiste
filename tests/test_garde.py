import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

from croquiste import garde


def decision(entree):
    sortie = io.StringIO()
    with mock.patch("sys.stdin", io.StringIO(entree)), redirect_stdout(sortie):
        garde.main()
    return sortie.getvalue()


def chemin(p):
    return decision(json.dumps({"tool_name": "Write", "tool_input": {"file_path": p}}))


class TestGarde(unittest.TestCase):
    def test_refuses(self):
        for p in (
            "p/croquiste/maquettes/a.html",
            "p/croquiste/maquettes/notes.txt",
            r"C:\projet\Croquiste\Maquettes\a.html",
            "docs/Mockups/login.HTML",
            "wireframes/x.svg",
            "docs/maquette-connexion.htm",
        ):
            with self.subTest(p):
                sortie = json.loads(chemin(p))["hookSpecificOutput"]
                self.assertEqual(sortie["hookEventName"], "PreToolUse")
                self.assertEqual(sortie["permissionDecision"], "deny")
                self.assertIn("render", sortie["permissionDecisionReason"])

    def test_autorises(self):
        for p in ("index.html", "docs/maquettes/notes.md", "croquiste/garde.py", "croquiste/index.html"):
            with self.subTest(p):
                self.assertEqual(chemin(p), "")

    def test_entree_invalide_passe(self):
        for entree in ("", "pas du json", "[]", '{"tool_input": {}}', '{"tool_input": {"file_path": 3}}'):
            with self.subTest(entree):
                self.assertEqual(decision(entree), "")


if __name__ == "__main__":
    unittest.main()
