import io
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from mcp.shared.memory import create_connected_server_and_client_session

import croquiste
from croquiste import render
from test_primitives import source

ECRAN = [
    {"fn": "frame", "args": [0, "Connexion"]},
    {"fn": "button", "args": [500, 400, "Continuer"], "kwargs": {"primary": True}},
    {"fn": "table", "args": [100, 100, 300, [["Nom", 150], ["Rôle", 150]], [["Alice", "admin"]]]},
]


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dossier = Path(self._tmp.name).resolve()
        self._avant = os.getcwd()
        os.chdir(self.dossier)

    def tearDown(self):
        os.chdir(self._avant)
        self._tmp.cleanup()

    def lire(self, nom):
        return (self.dossier / "croquiste" / "maquettes" / f"{nom}.html").read_text(encoding="utf-8")


class TestRender(Base):
    def test_ecran_simple(self):
        sortie = render(ECRAN, "connexion")
        page = self.lire("connexion")
        self.assertIn("Continuer", page)
        self.assertEqual(page.count('class="cadre"'), 1)
        self.assertEqual(source(page), ECRAN)
        dossier = self.dossier / "croquiste" / "maquettes"
        self.assertIn((dossier / "connexion.html").as_uri(), sortie)
        self.assertEqual([p.name for p in dossier.iterdir()], ["connexion.html"])

    def test_extension_html_toleree(self):
        render(ECRAN, "connexion.html")
        self.assertIn("Continuer", self.lire("connexion"))

    def test_deux_render_successifs_independants(self):
        render(ECRAN, "a")
        render([{"fn": "txt", "args": [0, 0, "seul"]}], "a")
        page = self.lire("a")
        self.assertIn("seul", page)
        self.assertNotIn("Continuer", page)

    def test_memes_appels_meme_fichier(self):
        render(ECRAN, "a")
        render(ECRAN, "b")
        self.assertEqual(self.lire("a"), self.lire("b"))

    def test_fonction_hors_liste_blanche_refusee(self):
        for fn in ("save", "page", "__init__", "__class__", "_div", None):
            with self.assertRaisesRegex(ValueError, "refusée"):
                render([{"fn": "frame", "args": [0, "x"]}, {"fn": fn, "args": []}], "a")
        self.assertFalse((self.dossier / "croquiste").exists())

    def test_mauvais_arguments_numero_appel(self):
        with self.assertRaisesRegex(ValueError, r"appel 1 \(button\).*signature : button\(x, y, label"):
            render([{"fn": "frame", "args": [0, "x"]}, {"fn": "button", "args": [0]}], "a")
        with self.assertRaisesRegex(ValueError, r"appel 0 \(box\)"):
            render([{"fn": "box", "args": [0, 0, 10, 10], "kwargs": {"fill": "x;y"}}], "a")
        self.assertFalse((self.dossier / "croquiste").exists())

    def test_liens_entre_ecrans(self):
        calls = ECRAN + [{"fn": "lien", "args": [500, 400, 120, 36, "Accueil"]},
                         {"fn": "frame", "args": [1400, "Accueil"]}]
        render(calls, "parcours")
        self.assertIn('data-cible="Accueil"', self.lire("parcours"))
        with self.assertRaisesRegex(ValueError, "« Accueil » : aucun cadre"):
            render(calls[:-1], "casse")
        self.assertEqual([p.name for p in (self.dossier / "croquiste" / "maquettes").iterdir()],
                         ["parcours.html"])

    def test_nom_invalide_refuse(self):
        for nom in ("../x", "a/b", "a\\b", "", ".html", "x y", None):
            with self.assertRaisesRegex(ValueError, "refusé"):
                render(ECRAN, nom)
        self.assertFalse((self.dossier / "croquiste").exists())

    def test_lien_symbolique_vers_exterieur_refuse(self):
        with tempfile.TemporaryDirectory() as ailleurs:
            try:
                (self.dossier / "croquiste").symlink_to(ailleurs, target_is_directory=True)
            except OSError:
                try:  # Windows sans droits : une jonction ne demande pas de privilège
                    import _winapi

                    _winapi.CreateJunction(ailleurs, str(self.dossier / "croquiste"))
                except (ImportError, OSError):
                    self.skipTest("création de lien refusée par le système")
            with self.assertRaisesRegex(ValueError, "sort du dossier courant"):
                render(ECRAN, "x")
            self.assertEqual(list(Path(ailleurs).iterdir()), [])

    def test_dossier_personnel_refuse(self):
        with mock.patch.object(Path, "home", return_value=self.dossier):
            with self.assertRaisesRegex(ValueError, '"cwd"'):
                render(ECRAN, "a")
        self.assertFalse((self.dossier / "croquiste").exists())

    def test_rien_sur_stdout(self):
        sortie = io.StringIO()
        with redirect_stdout(sortie):
            render(ECRAN, "a")
        self.assertEqual(sortie.getvalue(), "")

    def test_render_en_parallele(self):
        erreurs = []

        def dessine(i):
            try:
                calls = [{"fn": "txt", "args": [0, j, f"fil{i}-{j}"]} for j in range(200)]
                render(calls, f"p{i}")
            except Exception as e:  # remonte l'erreur au fil principal
                erreurs.append(e)

        fils = [threading.Thread(target=dessine, args=(i,)) for i in range(8)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertEqual(erreurs, [])
        for i in range(8):
            page = self.lire(f"p{i}")
            self.assertEqual(page.count(f"fil{i}-"), 200 * 2)  # dans la page et dans #croquis
            self.assertNotIn(f"fil{(i + 1) % 8}-", page)


class TestProtocole(Base, unittest.IsolatedAsyncioTestCase):
    async def test_outil_render_via_mcp(self):
        async with create_connected_server_and_client_session(croquiste.mcp) as client:
            outils = (await client.list_tools()).tools
            self.assertEqual([o.name for o in outils], ["render"])
            for texte in (outils[0].description, croquiste.mcp.instructions):
                self.assertIn("au lieu d'écrire soi-même du HTML", texte)
                self.assertIn("croquiste/maquettes/<nom>.html", texte)
            self.assertIn("image(x, y, src, w, h, opacity=1)", outils[0].description)
            self.assertIn("croquiste/captures/<nom>.png", outils[0].description)
            ok = await client.call_tool("render", {"calls": ECRAN, "nom": "a"})
            self.assertFalse(ok.isError)
            self.assertIn("Écrit", ok.content[0].text)
            ko = await client.call_tool("render", {"calls": [{"fn": "save"}], "nom": "b"})
            self.assertTrue(ko.isError)
            self.assertIn("refusée", ko.content[0].text)


if __name__ == "__main__":
    unittest.main()
