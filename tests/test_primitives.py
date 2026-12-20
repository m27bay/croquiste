import base64
import json
import os
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from croquiste.primitives import BLUE, IMAGE_MAX, Dessin

# PNG 1 × 1 transparent
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def source(page):
    """Liste d'appels relue depuis le bloc #croquis."""
    m = re.search(r'<script type="application/json" id="croquis">\n(.*?)\n</script>', page, re.S)
    return json.loads(m.group(1))


class Balises(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.scripts = 0
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.scripts += tag == "script"


class TestPrimitives(unittest.TestCase):
    def setUp(self):
        self.d = Dessin()

    def test_chaque_methode_produit_son_element(self):
        d = self.d
        d.frame(0, "Accueil", note="note")
        d.box(10, 10, 100, 50, fill="BLUE_BG", stroke="BLUE")
        d.txt(10, 70, "ligne 1\nligne 2", mono=True)
        d.hline(10, 120, 200)
        d.fleche([[0, 0], [50, 0], [50, 50]], dashed=True)
        d.button(10, 140, "OK", primary=True)
        d.badge(80, 140, "Actif", "OK", "#ebfbee")
        d.table(10, 200, 400, [["A", 100], ["B", 300]], [["1", "2"], ["3", "4"]], hl=1, mono=[0])
        d.overlay(0)
        page = d.page([])
        for attendu in ("Accueil", "note", "ligne 1\nligne 2", "bouton primaire", "Actif",
                        "<table", "class=hl", "<polyline", "stroke-dasharray", "rgba(15,23,42,.45)",
                        f"border:1px solid {BLUE}"):
            self.assertIn(attendu, page)
        self.assertEqual(len(d.els), 8)
        self.assertEqual(len(d.traits), 1)

    def test_texte_echappe(self):
        piege = "<script>alert(1)</script>"
        self.d.txt(0, 0, piege)
        self.d.table(0, 50, 100, [[piege, 100]], [[piege]])
        self.d.button(0, 200, piege)
        page = self.d.page([])
        self.assertNotIn(piege, page)
        self.assertEqual(Balises(page).scripts, 2)  # seulement #croquis et le rechargement

    def test_source_embarquee_relue_identique(self):
        calls = [{"fn": "txt", "args": [0, 0, "</script><!-- é <b>"]}]
        page = self.d.page(calls)
        self.assertEqual(source(page), calls)
        self.assertEqual(Balises(page).scripts, 2)

    def test_couleur_ou_nombre_invalide_refuse(self):
        for appel in (
            lambda: self.d.box(0, 0, 10, 10, fill='red;"><script>'),
            lambda: self.d.txt(0, 0, "a", color="url(x)"),
            lambda: self.d.box("0;", 0, 10, 10),
            lambda: self.d.box(0, 0, float("nan"), 10),
            lambda: self.d.box(0, 0, True, 10),
        ):
            with self.assertRaises(ValueError):
                appel()
        self.assertEqual(self.d.els, [])

    def test_table_incoherente_refusee(self):
        with self.assertRaisesRegex(ValueError, "ligne 0"):
            self.d.table(0, 0, 100, [["A", 50], ["B", 50]], [["seul"]])
        with self.assertRaisesRegex(ValueError, "colors"):
            self.d.table(0, 0, 100, [["A", 50]], [], colors=["INK", "INK"])

    def test_overlay_sans_cadre_refuse(self):
        with self.assertRaisesRegex(ValueError, "aucun cadre"):
            self.d.overlay(1400)

    def test_fleche_invalide_refusee(self):
        for pts in ([[0, 0]], [[0, 0], [0, 0]], [[0, 0], [1]], "0,0 1,1"):
            with self.assertRaises(ValueError):
                self.d.fleche(pts)

    def test_cadre_taille_reglable(self):
        self.d.frame(0, "Mobile", w=375, h=812)
        self.d.overlay(0)
        self.assertIn("width:375px;height:812px", self.d.els[-1])

    def test_cadre_place_en_2d(self):
        self.d.frame(1400, "Fiche", y=1000)
        self.d.overlay(1400, 1000)
        self.assertIn("left:1400px;top:1000px;width:1280px;height:800px", self.d.els[-1])
        self.assertEqual((self.d.w, self.d.h), (2680, 1800))
        with self.assertRaisesRegex(ValueError, "aucun cadre"):
            self.d.overlay(1400)  # y = 0 par défaut : pas de cadre là

    def test_lien_vers_cadre_declare_apres(self):
        self.d.frame(0, "Connexion")
        self.d.lien(500, 400, 120, 36, 'Accueil "<>')
        self.d.frame(1400, 'Accueil "<>')
        page = self.d.page([])
        self.assertIn('class="lien" href="#" data-cible="Accueil &quot;&lt;&gt;"', page)
        self.assertIn('data-titre="Accueil &quot;&lt;&gt;"', page)
        self.assertNotIn('"<>', page.split('id="croquis"')[0])

    def test_lien_cible_inconnue_ou_ambigue_refuse(self):
        self.d.frame(0, "A")
        self.d.lien(0, 0, 10, 10, "B")
        with self.assertRaisesRegex(ValueError, "« B » : aucun cadre de ce titre ; cadres : A"):
            self.d.page([])
        d = Dessin()
        d.frame(0, "A")
        d.frame(1400, "A")
        d.lien(0, 0, 10, 10, "A")
        with self.assertRaisesRegex(ValueError, "2 cadres portent ce titre"):
            d.page([])


class TestImage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dossier = Path(self._tmp.name).resolve()
        self._avant = os.getcwd()
        os.chdir(self.dossier)
        (self.dossier / "captures").mkdir()
        (self.dossier / "captures" / "a.png").write_bytes(PNG)
        self.d = Dessin()

    def tearDown(self):
        os.chdir(self._avant)
        self._tmp.cleanup()

    def test_image_integree(self):
        self.d.image(1400, 0, "captures/a.png", 1280, 800, opacity=0.5)
        el = self.d.els[-1]
        self.assertIn('src="data:image/png;base64,' + base64.b64encode(PNG).decode() + '"', el)
        self.assertIn("left:1400px;top:0px;width:1280px;height:800px;opacity:0.5", el)
        self.assertEqual((self.d.w, self.d.h), (2680, 800))

    def test_image_refusee(self):
        (self.dossier / "notes.txt").write_text("x")
        (self.dossier / "gros.png").write_bytes(b"\0" * (IMAGE_MAX + 1))
        with tempfile.TemporaryDirectory() as ailleurs:
            (Path(ailleurs) / "x.png").write_bytes(PNG)
            for src, motif in (
                ("../" + Path(ailleurs).name + "/x.png", "sort du dossier"),
                (str(Path(ailleurs) / "x.png"), "sort du dossier"),
                ("notes.txt", "format refusé"),
                ("absente.png", "introuvable"),
                ("gros.png", "plus de 10 Mo"),
                ("", "chemin"),
                (None, "chemin"),
            ):
                with self.subTest(src), self.assertRaisesRegex(ValueError, motif):
                    self.d.image(0, 0, src, 100, 100)
        for opacity in (-0.1, 1.5, "1", True):
            with self.subTest(opacity), self.assertRaisesRegex(ValueError, "opacity"):
                self.d.image(0, 0, "captures/a.png", 100, 100, opacity=opacity)
        self.assertEqual(self.d.els, [])


if __name__ == "__main__":
    unittest.main()
