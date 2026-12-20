"""Primitives de maquette : chaque méthode de `Dessin` ajoute un élément positionné en absolu.

Coordonnées en pixels sur une seule page. `save` écrit une page HTML autonome qui se recharge
seule toutes les 2 s, et qui garde dans un bloc `#croquis` la liste d'appels qui l'a produite.
"""

import base64
import html
import json
import math
import os
import re
import tempfile
from pathlib import Path

INK = "#1e1e1e"
MUTED = "#495057"
LINE = "#ced4da"
BLUE = "#1971c2"
BLUE_BG = "#e7f5ff"
NAVY = "#1e293b"
OK = "#2f9e44"
WARN = "#e8590c"
WARN_BG = "#fff4e6"
ERR = "#c92a2a"
ERR_BG = "#fff5f5"
OFF = "#868e96"
OFF_BG = "#475569"

COULEURS = {
    "INK": INK, "MUTED": MUTED, "LINE": LINE, "BLUE": BLUE, "BLUE_BG": BLUE_BG, "NAVY": NAVY,
    "OK": OK, "WARN": WARN, "WARN_BG": WARN_BG, "ERR": ERR, "ERR_BG": ERR_BG, "OFF": OFF,
    "OFF_BG": OFF_BG,
}

# Les couleurs finissent dans des attributs style : seules ces formes passent.
_COULEUR = re.compile(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20}")

# Formats acceptés par image, et taille maximale d'une capture intégrée.
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
          ".webp": "image/webp", ".gif": "image/gif"}
IMAGE_MAX = 10 * 1024 * 1024

SANS = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
MONO = "ui-monospace, 'Cascadia Mono', Consolas, monospace"


def _n(v, nom):
    """Nombre fini, sinon ValueError (les nombres finissent dans du CSS et du SVG)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{nom} doit être un nombre, reçu {v!r}")
    return f"{v:g}"


def _c(v, nom="couleur"):
    """Nom de constante (`BLUE`), code `#rrggbb` ou mot CSS (`white`, `transparent`)."""
    if isinstance(v, str) and v in COULEURS:
        return COULEURS[v]
    if not isinstance(v, str) or not _COULEUR.fullmatch(v):
        raise ValueError(f"{nom} invalide : {v!r} (attendu : BLUE, #1971c2, white…)")
    return v


def _t(s):
    return html.escape(str(s))


class Dessin:
    def __init__(self):
        self.els = []  # fragments HTML, dans l'ordre d'empilement
        self.traits = []  # fragments SVG des flèches
        self.cadres = {}  # abscisse -> (largeur, hauteur)
        self.w = 0  # étendue de la page, pour les barres de défilement
        self.h = 0

    def _etend(self, x, y, w, h):
        self.w = max(self.w, x + w)
        self.h = max(self.h, y + h)

    def _div(self, x, y, style, contenu="", classe=""):
        cls = f' class="{classe}"' if classe else ""
        self.els.append(
            f'<div{cls} style="left:{_n(x, "x")}px;top:{_n(y, "y")}px;{style}">{contenu}</div>'
        )

    def frame(self, x, name, note=None, w=1280, h=800):
        """Cadre d'écran à l'abscisse `x` (y = 0). Titre `name` et `note` au-dessus."""
        _n(w, "w"), _n(h, "h")
        entete = f"<b>{_t(name)}</b>" + (f"<span>{_t(note)}</span>" if note else "")
        self._div(
            x, 0, f"width:{_n(w, 'w')}px;height:{_n(h, 'h')}px",
            f'<div class="entete">{entete}</div>', "cadre",
        )
        self.cadres[x] = (w, h)
        self._etend(x, 0, w, h)

    def box(self, x, y, w, h, fill="transparent", stroke=LINE, rnd=True):
        """Rectangle."""
        rayon = "6px" if rnd else "0"
        self._div(
            x, y,
            f"width:{_n(w, 'w')}px;height:{_n(h, 'h')}px;background:{_c(fill, 'fill')};"
            f"border:1px solid {_c(stroke, 'stroke')};border-radius:{rayon}",
        )
        self._etend(x, y, w, h)

    def txt(self, x, y, s, size=13, color=INK, mono=False):
        """Texte ; `\\n` = plusieurs lignes."""
        police = MONO if mono else SANS
        self._div(
            x, y, f"font-size:{_n(size, 'size')}px;color:{_c(color, 'color')};font-family:{police}",
            _t(s), "texte",
        )
        lignes = str(s).split("\n")
        # shortcut: étendue estimée (0,6 em par caractère), sert seulement aux barres de défilement
        self._etend(x, y, max(map(len, lignes)) * size * 0.6, len(lignes) * size * 1.35)

    def hline(self, x, y, w):
        """Ligne horizontale."""
        self._div(x, y, f"width:{_n(w, 'w')}px;border-top:1px solid {LINE}")
        self._etend(x, y, w, 1)

    def fleche(self, pts, color=INK, dashed=False):
        """Flèche brisée passant par les points absolus `[[x, y], …]`, pointe sur le dernier."""
        if not isinstance(pts, list) or len(pts) < 2:
            raise ValueError("pts doit être une liste d'au moins 2 points [[x, y], …]")
        for p in pts:
            if not isinstance(p, list) or len(p) != 2:
                raise ValueError(f"point invalide : {p!r} (attendu [x, y])")
            _n(p[0], "x"), _n(p[1], "y")
            self._etend(p[0], p[1], 0, 0)
        c = _c(color)
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        d = math.hypot(x2 - x1, y2 - y1)
        if d == 0:
            raise ValueError("les deux derniers points de la flèche sont confondus")
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        pointe = [
            (x2, y2),
            (x2 - 10 * ux - 5 * uy, y2 - 10 * uy + 5 * ux),
            (x2 - 10 * ux + 5 * uy, y2 - 10 * uy - 5 * ux),
        ]
        tirets = ' stroke-dasharray="6 4"' if dashed else ""
        ligne = " ".join(f"{_n(px, 'x')},{_n(py, 'y')}" for px, py in pts)
        tete = " ".join(f"{px:.1f},{py:.1f}" for px, py in pointe)
        self.traits.append(
            f'<polyline points="{ligne}" fill="none" stroke="{c}" stroke-width="1.5"{tirets}/>'
            f'<polygon points="{tete}" fill="{c}"/>'
        )

    def button(self, x, y, label, primary=False):
        """Bouton ; largeur selon le libellé."""
        self._div(x, y, "", _t(label), "bouton primaire" if primary else "bouton")
        self._etend(x, y, len(str(label)) * 8 + 34, 36)

    def badge(self, x, y, label, color, bg):
        """Pastille colorée."""
        self._div(x, y, f"color:{_c(color, 'color')};background:{_c(bg, 'bg')}", _t(label), "badge")
        self._etend(x, y, len(str(label)) * 7 + 18, 22)

    def table(self, x, y, w, cols, rows, hl=None, mono=(), colors=None):
        """Tableau. `cols = [[titre, largeur], …]`, `rows = [[cellule, …], …]`,
        `hl` = index de ligne surlignée, `mono` = index de colonnes en chasse fixe,
        `colors` = couleur de texte par colonne (`None` = par défaut)."""
        if not isinstance(cols, list) or not all(isinstance(c, list) and len(c) == 2 for c in cols):
            raise ValueError("cols doit être [[titre, largeur], …]")
        if not isinstance(rows, list) or not all(isinstance(r, list) for r in rows):
            raise ValueError("rows doit être [[cellule, …], …]")
        colors = colors or [None] * len(cols)
        if len(colors) != len(cols):
            raise ValueError(f"colors : {len(colors)} couleurs pour {len(cols)} colonnes")
        styles = []
        for i, col in enumerate(colors):
            s = f"font-family:{MONO};" if i in mono else ""
            styles.append(s + (f"color:{_c(col)};" if col is not None else ""))
        tete = "".join(f'<th style="width:{_n(l, "largeur")}px">{_t(t)}</th>' for t, l in cols)
        corps = []
        for i, r in enumerate(rows):
            if len(r) != len(cols):
                raise ValueError(f"ligne {i} : {len(r)} cellules pour {len(cols)} colonnes")
            cellules = "".join(f'<td style="{s}">{_t(v)}</td>' for s, v in zip(styles, r))
            corps.append(f'<tr{" class=hl" if i == hl else ""}>{cellules}</tr>')
        self.els.append(
            f'<table style="left:{_n(x, "x")}px;top:{_n(y, "y")}px;width:{_n(w, "w")}px">'
            f'<thead><tr>{tete}</tr></thead><tbody>{"".join(corps)}</tbody></table>'
        )
        self._etend(x, y, w, 36 * (len(rows) + 1))

    def image(self, x, y, src, w, h, opacity=1):
        """Capture d'écran `src` (fichier du projet, png/jpg/webp/gif) dans la boîte w × h, proportions gardées."""
        if not isinstance(src, str) or not src:
            raise ValueError("src doit être le chemin d'une image du projet")
        cwd = Path.cwd().resolve()
        fichier = (cwd / src).resolve()
        if not fichier.is_relative_to(cwd):
            raise ValueError(f"{src!r} sort du dossier du projet {cwd}")
        mime = IMAGES.get(fichier.suffix.lower())
        if mime is None:
            raise ValueError(f"{src!r} : format refusé (attendu : {', '.join(IMAGES)})")
        if not fichier.is_file():
            raise ValueError(f"{src!r} : fichier introuvable")
        if fichier.stat().st_size > IMAGE_MAX:
            raise ValueError(f"{src!r} : plus de {IMAGE_MAX // 1024 // 1024} Mo")
        _n(opacity, "opacity")
        if not 0 <= opacity <= 1:
            raise ValueError(f"opacity doit être entre 0 et 1, reçu {opacity!r}")
        donnees = base64.b64encode(fichier.read_bytes()).decode("ascii")
        self.els.append(
            f'<img class="capture" alt="" src="data:{mime};base64,{donnees}" style="left:{_n(x, "x")}px;'
            f'top:{_n(y, "y")}px;width:{_n(w, "w")}px;height:{_n(h, "h")}px;opacity:{_n(opacity, "opacity")}">'
        )
        self._etend(x, y, w, h)

    def overlay(self, x):
        """Voile sombre sur le cadre d'abscisse `x` (fond de fenêtre modale)."""
        if x not in self.cadres:
            raise ValueError(f"aucun cadre à x={x!r} ; cadres : {sorted(self.cadres)}")
        w, h = self.cadres[x]
        self._div(x, 0, f"width:{w}px;height:{h}px;background:rgba(15,23,42,.45)")

    def page(self, calls):
        """Page HTML complète. `calls` est recopié dans le bloc `#croquis`."""
        # `<` échappé : le JSON ne peut ni fermer la balise <script> ni ouvrir un commentaire.
        source = json.dumps(calls, ensure_ascii=False, indent=1).replace("<", "\\u003c")
        w, h = math.ceil(self.w) + 40, math.ceil(self.h) + 40
        return _GABARIT.format(
            w=w, h=h, sans=SANS, ink=INK, muted=MUTED, line=LINE, blue=BLUE,
            blue_bg=BLUE_BG, els="\n".join(self.els), traits="".join(self.traits), source=source,
        )

    def save(self, path, calls):
        """Écrit la page d'un coup : fichier temporaire du même dossier, puis os.replace."""
        path = Path(path)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".croquiste-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(self.page(calls))
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


_GABARIT = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>croquiste</title>
<style>
body {{ margin: 0; background: #f1f3f5; font-family: {sans}; color: {ink}; }}
#page {{ position: relative; width: {w}px; height: {h}px; margin: 120px 60px 60px; }}
#page > * {{ position: absolute; box-sizing: border-box; }}
.cadre {{ background: #fff; border: 1px solid {line}; box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
.entete {{ position: absolute; bottom: 100%; left: 0; padding-bottom: 8px; font-size: 14px;
  white-space: pre; }}
.entete span {{ display: block; color: {muted}; font-size: 12px; margin-top: 2px; }}
.texte {{ white-space: pre; line-height: 1.35; }}
.bouton {{ padding: 8px 16px; border: 1px solid {line}; border-radius: 6px; background: #fff;
  font-size: 13px; white-space: nowrap; }}
.bouton.primaire {{ background: {blue}; border-color: {blue}; color: #fff; }}
.badge {{ padding: 2px 8px; border-radius: 10px; font-size: 12px; white-space: nowrap; }}
table {{ border-collapse: collapse; table-layout: fixed; font-size: 13px; background: #fff; }}
th {{ text-align: left; background: #f8f9fa; color: {muted}; font-weight: 600; }}
th, td {{ padding: 8px 10px; border-bottom: 1px solid {line}; overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap; }}
tr.hl td {{ background: {blue_bg}; }}
.capture {{ object-fit: contain; }}
#traits {{ position: absolute; left: 0; top: 0; overflow: visible; pointer-events: none; }}
</style>
</head>
<body>
<div id="page">
{els}
<svg id="traits" width="{w}" height="{h}">{traits}</svg>
</div>
<script type="application/json" id="croquis">
{source}
</script>
<script>
// Recharge toutes les 2 s pour suivre les modifications de l'agent, en gardant le défilement.
const cle = "croquiste:" + location.pathname;
const pos = JSON.parse(sessionStorage.getItem(cle) || "null");
if (pos) scrollTo(pos[0], pos[1]);
setInterval(() => {{
  sessionStorage.setItem(cle, JSON.stringify([scrollX, scrollY]));
  location.reload();
}}, 2000);
</script>
</body>
</html>
"""
