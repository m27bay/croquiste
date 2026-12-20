# Plan : croquiste

Serveur MCP qui permet à un agent (Claude Code, Codex CLI, Cursor, VS Code Copilot, Gemini CLI…)
de dessiner des maquettes d'écrans dans n'importe quel projet, quel que soit son langage.
Sortie : une page `.html` autonome, ouverte dans le navigateur, qui se recharge seule quand
l'agent la modifie.

## Objectif

- Mêmes primitives partout : un bouton est dessiné pareil dans tous les projets.
- Écrans propres à chaque projet : l'agent compose la page de connexion, etc. selon la demande
  et le contexte du projet ouvert. Aucun écran tout fait dans croquiste.
- Ouverture immédiate : un double-clic sur le fichier, aucun outil à installer pour voir.
  Le navigateur reste ouvert ; chaque modification apparaît sans rouvrir le fichier.
- Pas d'enfermement chez un fournisseur : MCP est un protocole ouvert, HTML aussi.
- Autonome : bibliothèque standard seule, aucune dépendance hors `mcp`.
- Repo générique : aucun contenu propre à un projet client (noms, écrans, données).

## Primitives (`croquiste/primitives.py`)

Classe `Dessin` : une instance par appel à `render`, qui garde la liste des éléments.
Aucun état global, aucun `print`. Coordonnées absolues en pixels sur une seule page.

| Méthode | Rôle | Rendu HTML |
|---|---|---|
| `frame(x, name, note=None, w=1280, h=800)` | Cadre d'écran à l'abscisse `x`, titre `name` au-dessus, `note` en dessous du titre. Convention : cadres côte à côte, `x = 0, 1400, 2800…` | `div` bordé |
| `box(x, y, w, h, fill="transparent", stroke=LINE, rnd=True)` | Rectangle | `div` |
| `txt(x, y, s, size=13, color=INK, mono=False)` | Texte (`\n` = plusieurs lignes) | `div`, `white-space: pre` |
| `hline(x, y, w)` | Ligne horizontale | `div` de 1 px |
| `fleche(pts, color=INK, dashed=False)` | Flèche brisée par les points absolus `[[x, y], …]` | `polyline` dans un calque SVG |
| `button(x, y, label, primary=False)` | Bouton | `div`, largeur auto (CSS) |
| `badge(x, y, label, color, bg)` | Pastille colorée | `span`, largeur auto |
| `table(x, y, w, cols, rows, hl=None, mono=(), colors=None)` | Tableau : `cols = [[titre, largeur], …]`, `rows = [[cellule, …], …]`, `hl` = index de ligne surlignée | `<table>` |
| `overlay(x)` | Voile sombre sur le cadre d'abscisse `x` (fond de fenêtre modale) | `div` semi-transparent |
| `lien(x, y, w, h, cible)` | Zone cliquable qui ouvre le cadre titré `cible` (mode prototype de la page : un écran à la fois) | `a` transparent, surligné au survol |
| `save(path)` | Écrit la page | — |

La largeur des boutons, pastilles et cellules vient du navigateur (CSS), pas d'une estimation.

Couleurs (constantes du module) : `INK #1e1e1e`, `MUTED #495057`, `LINE #ced4da`,
`BLUE #1971c2`, `BLUE_BG #e7f5ff`, `NAVY #1e293b`, `OK #2f9e44`, `WARN #e8590c`,
`WARN_BG #fff4e6`, `ERR #c92a2a`, `ERR_BG #fff5f5`, `OFF #868e96`, `OFF_BG #475569`.

### Page écrite

Un seul fichier `.html`, sans ressource externe (pas de CDN, marche hors ligne) :

- `<style>` commun, puis un `div` par élément (`position: absolute`), un calque `<svg>` pour
  les flèches.
- **Rechargement automatique** : petit script qui recharge la page toutes les 2 s et remet
  la position de défilement (`sessionStorage`). Marche en `file://`, sans serveur.
  `shortcut: recharge même sans changement (léger clignotement possible) ; passer à un petit
  serveur local avec notification si ça gêne.`
- **Source embarquée** : la liste d'appels reçue est recopiée dans la page
  (`<script type="application/json" id="croquis">`). Pour modifier un écran plus tard, l'agent
  relit ce bloc, change les appels et relance `render`. Pas de second fichier.
- **Échappement** : tout texte venu du modèle passe par `html.escape` ; dans le JSON embarqué,
  `</` devient `<\/` pour ne pas fermer la balise `<script>`.

## Hébergement

Aucun. Transport **stdio** : chaque client lance le serveur en local, comme sous-processus,
et le serveur écrit le fichier dans le projet ouvert. Pas d'URL, pas d'authentification.

Déclaration dans un projet (`.mcp.json` pour Claude Code ; format équivalent pour les autres
clients, à vérifier pour chacun) :

```json
{
  "mcpServers": {
    "croquiste": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/m27bay/croquiste.git@v0.1.0", "croquiste"]
    }
  }
}
```

`uvx` télécharge et met en cache la version indiquée ; changer le tag change la version.

Hors périmètre pour l'instant : transport HTTP hébergé (Cloud Run, Fly, Render…), utile
seulement pour les interfaces web (ChatGPT web, claude.ai) qui ne lancent pas de processus
local. Coût : authentification à gérer, fichier renvoyé dans la réponse au lieu d'être écrit.

## Conception

- **Un seul outil `render`**, pas un outil par primitive : un aller-retour, aucun état entre
  appels, comportement identique quel que soit le client.
  - Entrées : `calls` (liste de `{"fn": str, "args": list, "kwargs": dict}`), `path`
    (chemin du `.html`, relatif au dossier courant).
  - Sortie : chemin absolu écrit, son URL `file:///…` à ouvrir, nombre d'éléments.
  - Erreur : exception (erreur d'outil MCP) qui donne le numéro de l'appel fautif et la
    signature attendue.
- **Liste blanche** : `frame`, `box`, `txt`, `hline`, `fleche`, `button`, `badge`, `table`,
  `overlay`, `image`, `lien`. Tout autre `fn` est refusé. `save` n'est pas appelable : le serveur l'appelle
  lui-même. Jamais d'exécution de code Python reçu du modèle.
- **Sortie déterministe** : mêmes appels, même fichier (aucun aléatoire).
- **Remise à zéro et parallélisme** : un nouveau `Dessin()` à chaque `render`. Pas d'état
  partagé : deux `render` en parallèle ne se mélangent pas, donc pas de verrou. Seule
  ressource commune : le fichier de sortie. `save` écrit dans un fichier temporaire du même
  dossier puis `os.replace` : le navigateur ne lit jamais une page à moitié écrite, et deux
  écritures sur le même chemin donnent l'un des deux fichiers complet ; le dernier écrit gagne.
- **Dossier courant** : c'est le client qui lance le serveur et choisit son dossier de départ
  (Claude Code : racine du projet ; d'autres clients : peut-être le dossier personnel).
  `render` refuse d'écrire si `Path.cwd()` est le dossier personnel (`Path.home()`) ou la racine
  du disque, avec un message qui demande d'ajouter `"cwd": "<racine du projet>"` dans la
  config MCP du client.
- **Chemin de sortie** : `Path(path).resolve()` doit rester sous `Path.cwd().resolve()`
  (`is_relative_to`, couvre `..`, chemin absolu ailleurs et liens symboliques) ; créer les
  dossiers parents ; extension `.html` obligatoire.
- **Description de l'outil** : générée depuis la liste blanche (`inspect.signature` de chaque
  méthode), plus couleurs, convention des cadres, bloc `#croquis` pour modifier, et un court
  exemple d'appel.

## Structure

```
croquiste/
  croquiste/
    __init__.py       # serveur FastMCP + outil render + main()
    primitives.py     # classe Dessin, couleurs, gabarit HTML
  pyproject.toml      # dépendance : mcp>=1,<2 ; script : croquiste = "croquiste:main"
  tests/test_primitives.py
  tests/test_render.py
  README.md           # installation + config MCP à copier
  LICENSE             # MIT
  .gitignore
```

Dossier de paquet `croquiste/` : hatchling le trouve seul, aucune config de build en plus.
SDK : paquet officiel `mcp` (`from mcp.server.fastmcp import FastMCP`), Python >= 3.10.

## Étapes

1. `pyproject.toml` : nom `croquiste`, version `0.1.0`, `requires-python = ">=3.10"`,
   dépendance `mcp>=1,<2`, script `croquiste`, build hatchling. `LICENSE` : MIT.
2. `croquiste/primitives.py` : `frame`, `box`, `txt`, `save` d'abord ; ouvrir la page dans le
   navigateur, modifier, vérifier le rechargement ; puis les autres primitives.
3. `croquiste/__init__.py` : `FastMCP("croquiste")`, outil `render` (liste blanche, nouveau
   `Dessin`, contrôle du dossier courant et du chemin), `main()` qui lance `mcp.run()` (stdio).
4. Tests (`unittest`) :
   - primitives : chaque méthode produit l'élément attendu ; HTML lisible par `html.parser` ;
   - texte `<script>alert(1)</script>` dans un `txt` et dans une cellule : échappé ;
   - bloc `#croquis` : JSON relu identique aux appels envoyés, même avec `</script>` dedans ;
   - deux `render` successifs : le second ne contient pas les éléments du premier ;
   - deux `render` en parallèle (threads) vers deux chemins : chaque fichier ne contient que
     ses propres éléments ;
   - mêmes appels : fichiers identiques ;
   - `fn` hors liste blanche (`save`, `__init__`, `__class__`) : refusé, aucun fichier écrit ;
   - mauvais arguments : erreur qui cite le numéro de l'appel ;
   - chemin hors du dossier courant : refusé, dans trois cas : `sortie/../../x.html`,
     chemin absolu ailleurs, lien symbolique du projet vers un dossier extérieur (test sauté
     si le système refuse de créer le lien) ;
   - dossier courant = dossier personnel : refusé, message qui cite `"cwd"` ;
   - rien n'est écrit sur stdout.
5. `README.md` : rôle, installation (`uvx`), bloc `.mcp.json`, exemple de demande à l'agent.
6. Essai réel : déclarer le serveur dans un autre projet, demander « dessine un écran de
   connexion », ouvrir la page, demander une modification, la voir apparaître seule.
7. Git : `main` ne contient qu'un commit vide ; tout le travail se fait sur `develop`.
   Publication sur GitHub (`m27bay/croquiste`) et tag `v0.1.0` faits par l'utilisateur.

## Laissé de côté (ajoutable sans rien casser)

- Thème par projet (couleurs, polices) lu depuis un fichier du projet.
- Style « dessiné à la main » (aujourd'hui : maquette nette, traits droits).
- Export vers d'autres formats (SVG, PNG, Excalidraw).
- Transport HTTP hébergé pour les interfaces web.
- Publication sur PyPI (le nom `croquiste` était libre sur PyPI et GitHub au 2026-12-19,
  non réservé).

## Points d'attention

- `uvx` (uv) doit être installé sur chaque machine.
- Format de config MCP des clients autres que Claude Code non vérifié, ni le dossier dans
  lequel chacun lance le serveur (le README donne `"cwd"` pour chaque client).
- Rechargement toutes les 2 s : vérifié dans Chrome en `file://` (rechargement, défilement
  gardé, modification visible) ; Firefox et Edge non vérifiés. Le panneau navigateur de
  Claude Desktop sert une copie figée : la page ne s'y recharge pas.
- FastMCP : une exception dans l'outil donne `isError: true` et le message
  `Error executing tool render: …` (vérifié, client stdio réel).
