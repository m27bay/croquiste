"""croquiste : serveur MCP (stdio) avec un seul outil, `render`, qui dessine une maquette HTML."""

import inspect
import re
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .primitives import COULEURS, Dessin

DOSSIER = Path("croquiste", "maquettes")  # seul emplacement où render écrit

# Seules ces méthodes sont appelables par le modèle ; jamais de code Python reçu.
AUTORISEES = ("frame", "box", "txt", "hline", "fleche", "button", "badge", "table", "overlay", "image", "lien")


def _signature(fn):
    return f"{fn}{inspect.signature(getattr(Dessin, fn))}".replace("(self, ", "(")


def render(calls: list[dict], nom: str) -> str:
    """Dessine les appels dans la page croquiste/maquettes/<nom>.html du dossier courant."""
    cwd = Path.cwd().resolve()
    if cwd == Path.home().resolve() or cwd.parent == cwd:
        raise ValueError(
            f"le serveur tourne dans {cwd} (dossier personnel ou racine du disque), pas dans un "
            'projet : ajoutez "cwd": "<racine du projet>" à la config MCP de croquiste dans ce client'
        )
    base = nom[:-5] if isinstance(nom, str) and nom.lower().endswith(".html") else nom
    if not isinstance(base, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", base):
        raise ValueError(f"nom {nom!r} refusé : lettres, chiffres, - et _ seulement (ex. \"connexion\")")
    dossier = cwd / DOSSIER
    # Seul le plus proche dossier existant est résolu : sous Windows, resolve() d'un chemin
    # en cours de création par un autre fil peut rendre un préfixe \\?\ et fausser le test.
    existant = next(p for p in (dossier, dossier.parent, cwd) if p.exists())
    if not existant.resolve().is_relative_to(cwd):  # jonction ou lien posé sur croquiste/
        raise ValueError(f"{DOSSIER.as_posix()} sort du dossier courant {cwd}")
    cible = dossier / f"{base}.html"
    if not isinstance(calls, list):
        raise ValueError("calls doit être une liste")

    d = Dessin()
    for i, c in enumerate(calls):
        fn = c.get("fn") if isinstance(c, dict) else None
        if fn not in AUTORISEES:
            raise ValueError(f"appel {i} : fonction {fn!r} refusée ; autorisées : {', '.join(AUTORISEES)}")
        args, kwargs = c.get("args", []), c.get("kwargs", {})
        if not isinstance(args, list) or not isinstance(kwargs, dict):
            raise ValueError(f"appel {i} ({fn}) : args doit être une liste et kwargs un objet")
        try:
            getattr(d, fn)(*args, **kwargs)
        except (TypeError, ValueError) as e:
            raise ValueError(f"appel {i} ({fn}) : {e} ; signature : {_signature(fn)}") from None

    cible.parent.mkdir(parents=True, exist_ok=True)
    d.save(cible, calls)
    return f"Écrit : {cible}\nOuvrir : {cible.as_uri()}\n{len(d.els) + len(d.traits)} éléments"


QUAND = (
    "Obligatoire pour toute maquette, wireframe, croquis ou prototype d'écran demandé par "
    "l'utilisateur, au lieu d'écrire soi-même du HTML, du SVG ou un autre fichier de dessin : "
    "ne jamais écrire une maquette à la main. Le fichier va dans croquiste/maquettes/<nom>.html."
)

DESCRIPTION = f"""Dessine une maquette d'écrans et l'écrit dans une page HTML autonome.
{QUAND}

La page se recharge seule toutes les 2 s dans le navigateur : relancer render avec le même
nom suffit pour que l'utilisateur voie la modification. Chaque appel réécrit toute la page.

calls : liste d'appels {{"fn": nom, "args": [...], "kwargs": {{...}}}}, exécutés dans l'ordre
(les suivants s'affichent au-dessus). nom : nom court de la page (lettres, chiffres, - et _),
écrite dans croquiste/maquettes/<nom>.html à la racine du projet.

Fonctions (coordonnées absolues en pixels sur toute la page) :
{chr(10).join("- " + _signature(fn) + " : " + inspect.getdoc(getattr(Dessin, fn)).replace(chr(10), " ") for fn in AUTORISEES)}

Couleurs : {", ".join(COULEURS)} (par leur nom), ou un code #rrggbb, ou white / transparent.
Convention : un cadre par écran, en grille : colonnes à x = 0, 1400, 2800…, rangées à
y = 0, 1000, 2000… (une rangée par parcours ou par module, par exemple). Le contenu d'un cadre
placé en (x, y) va de x à x + 1280 et de y à y + 800, en coordonnées absolues.

Liens entre écrans : lien(x, y, w, h, cible) par-dessus un bouton de l'écran A, cible = titre
(name) du cadre B, qui doit être unique. Le bouton Prototype de la page montre un écran à la
fois : un clic sur un lien affiche l'écran cible, Échap revient à la vue d'ensemble.

Modifier une page existante : lire le bloc <script type="application/json" id="croquis"> du
fichier, qui contient la liste calls qui l'a produite, la modifier, relancer render avec le même nom.

À partir d'une capture d'écran (image fournie, ou capture de l'application lancée) : placer
l'image dans croquiste/captures/<nom>.png, la regarder, dessiner un wireframe fidèle avec les
primitives dans un cadre à x = 0, et joindre la capture dans un second cadre « Capture » à
x = 1400 avec image(1400, 0, "croquiste/captures/<nom>.png", 1280, 800). Si l'utilisateur
demande le wireframe seul (sans capture), pas de cadre « Capture » ni d'image.

Exemple :
[{{"fn": "frame", "args": [0, "Connexion"]}},
 {{"fn": "txt", "args": [500, 260, "Se connecter"], "kwargs": {{"size": 24}}}},
 {{"fn": "box", "args": [500, 320, 280, 36]}},
 {{"fn": "txt", "args": [510, 330, "E-mail"], "kwargs": {{"color": "MUTED"}}}},
 {{"fn": "button", "args": [500, 380, "Continuer"], "kwargs": {{"primary": true}}}}]
"""

mcp = FastMCP("croquiste", instructions=f"Outil render : {QUAND}")
mcp.tool(name="render", description=DESCRIPTION)(render)


def main():
    mcp.run()  # stdio
