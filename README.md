# croquiste

Serveur MCP qui permet à un agent (Claude Code, Codex CLI, Cursor, VS Code Copilot, Gemini CLI…)
de dessiner des maquettes d'écrans dans n'importe quel projet.

L'agent appelle un seul outil, `render`, avec une liste de primitives (`frame`, `box`, `txt`,
`button`, `table`…) et un nom. croquiste écrit une page `.html` autonome dans
`croquiste/maquettes/<nom>.html`, à la racine du projet. Ouvrez-la dans
le navigateur et laissez l'onglet ouvert : elle se recharge toute seule toutes les 2 s, donc
chaque modification de l'agent apparaît sans rouvrir le fichier.

## Installation

Il faut [uv](https://docs.astral.sh/uv/) sur la machine :

```powershell
winget install astral-sh.uv
```

### Claude Code : le plugin

Le plugin rend croquiste disponible dans tous les projets et le rend obligatoire pour les
maquettes. Dans Claude Code :

```text
/plugin marketplace add m27bay/croquiste
/plugin install croquiste@croquiste
```

Une fois le plugin activé :

- le serveur `croquiste` est lancé dans chaque projet, depuis la copie du plugin (même version) ;
- un hook refuse à Claude d'écrire lui-même une maquette et le renvoie vers `render`. Il bloque
  tout fichier sous `croquiste/maquettes/`, et tout `.html`, `.htm` ou `.svg` dont le chemin
  contient `maquette`, `mockup` ou `wireframe`.

Désactivez le plugin (`/plugin`) pour tout retirer d'un coup.

### Autres clients, ou sans le plugin

Déclarer le serveur dans le projet. Pour Claude Code, fichier `.mcp.json` à la racine :

```json
{
  "mcpServers": {
    "croquiste": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/m27bay/croquiste.git@v0.7.0", "croquiste"]
    }
  }
}
```

Les autres clients (Codex CLI, Cursor, VS Code, Gemini CLI) ont un format proche : même
commande, mêmes arguments, dans leur propre fichier de configuration MCP.

`uvx` télécharge et met en cache la version du tag (`@v0.7.0`) ; pour changer de version,
changez le tag. Les versions sont listées dans les
[tags](https://github.com/m27bay/croquiste/tags).

### Dossier de travail

croquiste écrit dans `croquiste/maquettes/` sous le dossier depuis lequel le client le lance,
et nulle part ailleurs. Claude Code le lance à la racine du projet. Si un client le lance depuis le dossier
personnel ou la racine du disque, `render` refuse avec un message : réglez alors le dossier de
travail du serveur dans la configuration de ce client (souvent une clé `cwd`) sur la racine du
projet.

## Utilisation

Demandez simplement à l'agent :

> Dessine un écran de connexion.

L'agent choisit un nom court (`connexion`) et croquiste écrit `croquiste/maquettes/connexion.html`.

Puis ouvrez le fichier dans votre navigateur (l'outil renvoie son URL `file:///…`) et
laissez l'onglet ouvert. Pour modifier :

> Ajoute un lien « Mot de passe oublié » sous le bouton.

La page garde la liste d'appels qui l'a produite (bloc `<script id="croquis">`) : l'agent la
relit, la modifie et relance `render`, même dans une autre session.

### Démo

Le dossier [`exemple/`](exemple/) contient une petite application web fictive (connexion, liste,
détail et création de tâches), en HTML et CSS. Clonez le dépôt, ouvrez-le dans votre agent, puis
demandez :

> Fais la maquette de toute l'appli du dossier `exemple/`, avec les liens entre écrans.

## Primitives

| Fonction | Rôle |
|---|---|
| `frame(x, name, note=None, w=1280, h=800, y=0)` | Cadre d'écran au point (`x`, `y`), titre et note au-dessus. Cadres en grille : colonnes à `x = 0, 1400, 2800…`, rangées à `y = 0, 1000, 2000…` |
| `box(x, y, w, h, fill="transparent", stroke=LINE, rnd=True)` | Rectangle |
| `txt(x, y, s, size=13, color=INK, mono=False)` | Texte, `\n` = plusieurs lignes |
| `hline(x, y, w)` | Ligne horizontale |
| `fleche(pts, color=INK, dashed=False)` | Flèche brisée `[[x, y], …]` |
| `button(x, y, label, primary=False, color=None)` | Bouton ; `color` = fond d'un bouton principal |
| `icone(x, y, nom, size=16, color=INK)` | Icône au trait : `trash`, `pencil`, `plus`, `x`, `check`, `search`, `user`, `settings`, `menu`, `bell`, `chevron-left`, `chevron-right`, `chevron-down`, `eye`, `download` |
| `badge(x, y, label, color, bg)` | Pastille colorée |
| `table(x, y, w, cols, rows, hl=None, mono=(), colors=None)` | Tableau |
| `overlay(x, y=0)` | Voile sombre sur le cadre placé en (`x`, `y`) (fond de fenêtre modale) |
| `lien(x, y, w, h, cible)` | Zone cliquable (par-dessus un bouton) qui ouvre le cadre titré `cible` |

Liens entre écrans : le bouton **▶ Prototype** de la page montre un écran à la fois, ajusté à la
fenêtre. Un clic sur un lien affiche l'écran cible, `Échap` revient à la vue d'ensemble. En vue
d'ensemble, les liens se surlignent au survol et un clic ajuste la vue sur l'écran cible, sans
passer en mode prototype : l'écran cible est surligné en bleu et clignote deux fois, le reste assombri.

Navigation dans la vue d'ensemble, comme dans un outil de design :

- `Ctrl` + molette (ou pincement du pavé tactile) zoome, centré sur le curseur ;
- clic droit + glisser déplace la vue ;
- **Tout voir** ajuste le zoom pour montrer tous les écrans ;
- le panneau **Écrans**, à gauche, liste les cadres : un clic ajuste la vue sur l'écran (en mode
  prototype, il l'affiche). Un clic sur son titre le replie ou le déplie.

Zoom et position survivent au rechargement automatique.

Un projet entier tient dans une page : demandez par exemple « fais la maquette de toute l'appli
dans la page `appli`, une rangée par module ». Les écrans sont rangés en grille, reliés par des
`lien`.

Couleurs : `INK`, `MUTED`, `LINE`, `BLUE`, `BLUE_BG`, `NAVY`, `OK`, `WARN`, `WARN_BG`, `ERR`,
`ERR_BG`, `OFF`, `OFF_BG`, ou un code `#rrggbb`.

Les primitives sont décrites à l'agent dans la description de l'outil : inutile de les
connaître pour s'en servir.

## Limites

- Le hook du plugin repère les maquettes par leur chemin : une maquette écrite à la main sous
  un autre nom, ou via une commande shell, passe. Un fichier légitime nommé `mockup.html` est
  refusé.
- Le hook lance `uvx` avant chaque écriture de fichier de Claude (quelques centaines de ms).
- Maquettes nettes (traits droits), pas de style « dessiné à la main ».
- La page se recharge toutes les 2 s, même sans changement : un léger clignotement est
  possible.
- Certains aperçus intégrés (par exemple le panneau navigateur de Claude Desktop) affichent
  une copie figée du fichier : ouvrez la page dans un vrai navigateur pour le rechargement.

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). En bref :

```powershell
uv sync
uv run python -m unittest discover -s tests
```

## Licence

[MIT](LICENSE).
