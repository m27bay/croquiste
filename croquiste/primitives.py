"""Primitives de maquette : chaque méthode de `Dessin` ajoute un élément positionné en absolu.

Coordonnées en pixels sur une seule page. `save` écrit une page HTML autonome qui se recharge
seule toutes les 2 s, et qui garde dans un bloc `#croquis` la liste d'appels qui l'a produite.
"""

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


# Icônes au trait sur une grille 24 × 24, dessinées pour croquiste (style façon Lucide).
ICONES = {
    "trash": '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M6 6l1 14h10l1-14"/>',
    "pencil": '<path d="M16 3l5 5L8 21H3v-5z"/><path d="M14 5l5 5"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "check": '<path d="M4 12l5 5L20 6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-7 8-7s8 3 8 7"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="7"/>'
                '<path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9L7 7M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "bell": '<path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 21h4"/>',
    "chevron-left": '<path d="M15 6l-6 6 6 6"/>',
    "chevron-right": '<path d="M9 6l6 6-6 6"/>',
    "chevron-down": '<path d="M6 9l6 6 6-6"/>',
    "eye": '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "download": '<path d="M12 3v12M7 10l5 5 5-5M4 21h16"/>',
}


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
        self.cadres = {}  # (x, y) -> (largeur, hauteur)
        self.titres = []  # titres des cadres, cibles possibles des liens
        self.cibles = []  # cibles des liens, vérifiées par page()
        self.w = 0  # étendue de la page, pour les barres de défilement
        self.h = 0

    def _etend(self, x, y, w, h):
        self.w = max(self.w, x + w)
        self.h = max(self.h, y + h)

    def _div(self, x, y, style, contenu="", classe="", attrs=""):
        cls = f' class="{classe}"' if classe else ""
        self.els.append(
            f'<div{cls}{attrs} style="left:{_n(x, "x")}px;top:{_n(y, "y")}px;{style}">{contenu}</div>'
        )

    def frame(self, x, name, note=None, w=1280, h=800, y=0):
        """Cadre d'écran au point (x, y). Titre `name` et `note` au-dessus."""
        _n(w, "w"), _n(h, "h"), _n(y, "y")
        entete = f"<b>{_t(name)}</b>" + (f"<span>{_t(note)}</span>" if note else "")
        self._div(
            x, y, f"width:{_n(w, 'w')}px;height:{_n(h, 'h')}px",
            f'<div class="entete">{entete}</div>', "cadre", f' data-titre="{_t(name)}"',
        )
        self.cadres[x, y] = (w, h)
        self.titres.append(str(name))
        self._etend(x, y, w, h)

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

    def button(self, x, y, label, primary=False, color=None):
        """Bouton ; largeur selon le libellé. `color` = fond d'un bouton principal (texte blanc)."""
        style = f"background:{_c(color)};border-color:{_c(color)}" if color else ""
        self._div(x, y, style, _t(label), "bouton primaire" if primary or color else "bouton")
        self._etend(x, y, len(str(label)) * 8 + 34, 36)

    def icone(self, x, y, nom, size=16, color=INK):
        """Icône `nom` dans un carré de `size` px, couleur `color`."""
        if not isinstance(nom, str) or nom not in ICONES:
            raise ValueError(f"icône inconnue : {nom!r} ; disponibles : {', '.join(ICONES)}")
        s = _n(size, "size")
        svg = ('<svg viewBox="0 0 24 24" width="100%" height="100%" fill="none" stroke="currentColor" '
               f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONES[nom]}</svg>')
        self._div(x, y, f"width:{s}px;height:{s}px;color:{_c(color)}", svg, "icone")
        self._etend(x, y, size, size)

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

    def overlay(self, x, y=0):
        """Voile sombre sur le cadre placé en (x, y) (fond de fenêtre modale)."""
        if (x, y) not in self.cadres:
            raise ValueError(f"aucun cadre en (x={x!r}, y={y!r}) ; cadres (x, y) : {sorted(self.cadres)}")
        w, h = self.cadres[x, y]
        self._div(x, y, f"width:{w}px;height:{h}px;background:rgba(15,23,42,.45)")

    def lien(self, x, y, w, h, cible):
        """Zone cliquable (à poser après le bouton ou l'élément visé) qui ouvre le cadre titré `cible`."""
        self.els.append(
            f'<a class="lien" href="#" data-cible="{_t(cible)}" style="left:{_n(x, "x")}px;'
            f'top:{_n(y, "y")}px;width:{_n(w, "w")}px;height:{_n(h, "h")}px"></a>'
        )
        self.cibles.append(str(cible))
        self._etend(x, y, w, h)

    def page(self, calls):
        """Page HTML complète. `calls` est recopié dans le bloc `#croquis`."""
        # Vérifié ici, pas dans lien : un lien vise souvent un cadre déclaré après lui.
        for c in self.cibles:
            n = self.titres.count(c)
            if n != 1:
                cas = "aucun cadre de ce titre" if n == 0 else f"{n} cadres portent ce titre"
                raise ValueError(f"lien vers « {c} » : {cas} ; cadres : {', '.join(self.titres)}")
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
body {{ margin: 0; padding: 120px 60px 60px 280px; background: #f1f3f5; font-family: {sans}; color: {ink}; }}
#page {{ position: relative; width: {w}px; height: {h}px; }}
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
th, td {{ box-sizing: border-box; padding: 8px 10px; border-bottom: 1px solid {line}; overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap; }}
tr.hl td {{ background: {blue_bg}; }}
#traits {{ position: absolute; left: 0; top: 0; overflow: visible; pointer-events: none; }}
.lien {{ cursor: pointer; border-radius: 6px; }}
.lien:hover, .lien:focus-visible {{ background: rgba(25,113,194,.15); outline: 2px solid {blue}; }}
/* Cible d'un lien en vue d'ensemble : contour bleu, le reste assombri, deux clignotements. */
#halo {{ position: absolute; z-index: 10; pointer-events: none; opacity: 0;
  outline: 4px solid {blue}; box-shadow: 0 0 0 100000px rgba(0,0,0,.35); }}
#halo.on {{ animation: clignote 1.6s ease-in-out; }}
@keyframes clignote {{ 0%, 15% {{ opacity: 1; }} 35% {{ opacity: 0; }} 50%, 65% {{ opacity: 1; }} 100% {{ opacity: 0; }} }}
#outils {{ position: fixed; top: 16px; left: 16px; z-index: 1; display: flex; gap: 8px; }}
.outil {{ padding: 8px 14px; border: 1px solid {line}; border-radius: 6px; background: #fff;
  font: 13px {sans}; cursor: pointer; }}
#ecrans {{ position: fixed; top: 60px; left: 16px; z-index: 1; width: 220px; max-height: calc(100vh - 76px);
  overflow: auto; box-sizing: border-box; padding: 6px; border: 1px solid {line}; border-radius: 6px;
  background: #fff; font-size: 13px; }}
#ecrans summary {{ padding: 4px 8px; color: {muted}; font-size: 12px; font-weight: 600; cursor: pointer; }}
#ecrans[open] summary {{ margin-bottom: 2px; }}
#ecrans button {{ display: block; width: 100%; padding: 6px 8px; border: 0; border-radius: 4px;
  background: none; font: inherit; color: inherit; text-align: left; cursor: pointer;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
#ecrans button:hover, #ecrans button:focus-visible {{ background: {blue_bg}; }}
body.glisse, body.glisse * {{ cursor: grabbing !important; user-select: none; }}
body.proto {{ overflow: hidden; background: #343a40; }}
body.proto #ecrans {{ display: none; }}
body.proto #page {{ position: fixed; left: 0; top: 0; margin: 0; transform-origin: 0 0; }}
</style>
</head>
<body>
<div id="outils"><button id="proto" class="outil" type="button">▶ Prototype</button><button id="tout" class="outil" type="button">Tout voir</button></div>
<details id="ecrans" open><summary>Écrans</summary></details>
<div id="page">
{els}
<svg id="traits" width="{w}" height="{h}">{traits}</svg>
</div>
<script type="application/json" id="croquis">
{source}
</script>
<script>
// Recharge toutes les 2 s pour suivre les modifications de l'agent, en gardant défilement et zoom.
const cle = "croquiste:" + location.pathname;
const page = document.getElementById("page");
const PX = 280, PY = 120, W = {w}, H = {h};  // padding gauche et haut du body, taille de la page
const borne = v => Math.min(4, Math.max(0.1, v));
const pos = JSON.parse(sessionStorage.getItem(cle) || "null");
let z = (pos && pos[2]) || 1;
page.style.zoom = z;
if (pos) scrollTo(pos[0], pos[1]);

// Zoom de la vue d'ensemble : Ctrl (ou ⌘) + molette, pincement compris, centré sur le curseur.
addEventListener("wheel", e => {{
  if (!(e.ctrlKey || e.metaKey) || actuel !== null) return;
  e.preventDefault();
  const z2 = borne(z * Math.exp(-e.deltaY * 0.002));
  const r = page.getBoundingClientRect();
  const u = (e.clientX - r.left) / z, v = (e.clientY - r.top) / z;
  z = z2;
  page.style.zoom = z;
  scrollTo(PX + u * z - e.clientX, PY + v * z - e.clientY);
}}, {{ passive: false }});

// Déplacer la vue : clic droit + glisser.
let glisse = null;
addEventListener("pointerdown", e => {{
  if (actuel !== null || e.button !== 2) return;
  glisse = [e.clientX, e.clientY];
  document.body.classList.add("glisse");
}});
// Pas de menu contextuel en vue d'ensemble : sous macOS et Linux, il s'ouvre dès l'appui et couperait le glisser.
addEventListener("contextmenu", e => {{ if (actuel === null) e.preventDefault(); }});
addEventListener("pointermove", e => {{
  if (!glisse) return;
  scrollBy(glisse[0] - e.clientX, glisse[1] - e.clientY);
  glisse = [e.clientX, e.clientY];
}});
for (const t of ["pointerup", "pointercancel"]) addEventListener(t, () => {{
  glisse = null;
  document.body.classList.remove("glisse");
}});

// Position et taille d'un cadre, lues dans son style : indépendantes du zoom.
const boite = f => ({{ x: parseFloat(f.style.left), y: parseFloat(f.style.top),
  w: parseFloat(f.style.width), h: parseFloat(f.style.height) }});
function zoome(z2, sx, sy) {{
  z = z2;
  page.style.zoom = z;
  scrollTo(sx, sy);
}}
function toutVoir() {{
  zoome(borne(Math.min((innerWidth - PX - 40) / W, (innerHeight - PY - 40) / H)), 0, 0);
}}
// Ajuste un cadre à la place laissée à droite du panneau des écrans, centré.
function vise(f) {{
  const b = boite(f), g = 252, cx = g + (innerWidth - g) / 2, cy = (innerHeight + 40) / 2;
  const z2 = borne(Math.min((innerWidth - g - 60) / b.w, (innerHeight - 160) / b.h));
  zoome(z2, PX + (b.x + b.w / 2) * z2 - cx, PY + (b.y + b.h / 2) * z2 - cy);
}}

// Mode prototype : un seul cadre à l'écran, ajusté à la fenêtre ; un clic sur un lien montre sa cible.
const bouton = document.getElementById("proto");
const cadres = [...document.querySelectorAll(".cadre")];
let actuel = null;
function montre(titre) {{
  const f = cadres.find(c => c.dataset.titre === titre);
  if (!f) return quitte();
  const {{ x, y, w, h }} = boite(f);
  const s = Math.min((innerWidth - 40) / w, (innerHeight - 40) / h);
  const ox = (innerWidth - w * s) / 2, oy = (innerHeight - h * s) / 2;
  document.body.classList.add("proto");
  page.style.zoom = 1;
  page.style.transform = `translate(${{ox}}px,${{oy}}px) scale(${{s}}) translate(${{-x}}px,${{-y}}px)`;
  page.style.clipPath = `inset(${{y}}px ${{W - x - w}}px ${{H - y - h}}px ${{x}}px)`;
  bouton.textContent = "Vue d'ensemble";
  actuel = titre;
  sessionStorage.setItem(cle + ":proto", titre);
}}
function quitte() {{
  document.body.classList.remove("proto");
  page.style.transform = page.style.clipPath = "";
  page.style.zoom = z;
  bouton.textContent = "▶ Prototype";
  actuel = null;
  sessionStorage.removeItem(cle + ":proto");
}}
// En vue d'ensemble, un lien ajuste la vue sur sa cible sans passer en mode prototype.
page.addEventListener("click", e => {{
  const l = e.target.closest(".lien");
  if (!l) return;
  e.preventDefault();
  if (actuel !== null) return montre(l.dataset.cible);
  const f = cadres.find(c => c.dataset.titre === l.dataset.cible);
  if (f) {{ vise(f); surligne(f); }}
}});
const halo = document.createElement("div");
halo.id = "halo";
page.append(halo);
halo.addEventListener("animationend", () => halo.classList.remove("on"));
function surligne(f) {{
  const b = boite(f);
  Object.assign(halo.style, {{ left: b.x + "px", top: b.y + "px", width: b.w + "px", height: b.h + "px" }});
  halo.classList.remove("on");
  void halo.offsetWidth;  // relance l'animation si on reclique pendant qu'elle tourne
  halo.classList.add("on");
}}
bouton.addEventListener("click", () => {{
  if (actuel !== null) return quitte();
  // Premier écran : le plus haut, puis le plus à gauche.
  const premier = cadres.map(c => [boite(c), c]).sort(([a], [b]) => a.y - b.y || a.x - b.x)[0];
  if (premier) montre(premier[1].dataset.titre);
}});
document.getElementById("tout").addEventListener("click", () => {{
  if (actuel !== null) quitte();
  toutVoir();
}});

// Panneau des écrans : un clic ajuste la vue sur l'écran (ou l'affiche en mode prototype).
const ecrans = document.getElementById("ecrans");
for (const c of cadres) {{
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = b.title = c.dataset.titre;
  b.addEventListener("click", () => (actuel !== null ? montre(c.dataset.titre) : vise(c)));
  ecrans.append(b);
}}
// Panneau replié ou déplié : gardé au rechargement.
if (sessionStorage.getItem(cle + ":ecrans") === "0") ecrans.open = false;
ecrans.addEventListener("toggle", () => sessionStorage.setItem(cle + ":ecrans", ecrans.open ? "1" : "0"));
addEventListener("keydown", e => {{ if (e.key === "Escape" && actuel !== null) quitte(); }});
addEventListener("resize", () => {{ if (actuel !== null) montre(actuel); }});
const enCours = sessionStorage.getItem(cle + ":proto");
if (enCours !== null) montre(enCours);

setInterval(() => {{
  if (glisse || halo.classList.contains("on")) return;  // ne pas couper un déplacement ni un clignotement
  sessionStorage.setItem(cle, JSON.stringify([scrollX, scrollY, z]));
  location.reload();
}}, 2000);
</script>
</body>
</html>
"""
