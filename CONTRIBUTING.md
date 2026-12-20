# Contribuer à croquiste

Merci de votre intérêt ! Les contributions sont bienvenues : signalement de bug, idée,
correction, nouvelle primitive.

## Signaler un bug ou proposer une idée

Ouvrez une [issue](https://github.com/m27bay/croquiste/issues) avec :

- ce que vous avez demandé à l'agent, ou la liste `calls` envoyée à `render` (le bloc
  `<script id="croquis">` de la page la contient) ;
- ce que vous attendiez et ce que vous avez obtenu ;
- le client MCP (Claude Code, Cursor…), le système et le navigateur.

## Préparer l'environnement

Il faut [uv](https://docs.astral.sh/uv/) et Git.

```powershell
git clone https://github.com/m27bay/croquiste.git
cd croquiste
git switch develop
uv sync
uv run python -m unittest discover -s tests
```

## Branches

- `develop` : branche de travail. Partez d'elle et ouvrez vos pull requests vers elle.
- `main` : versions publiées.
- Une version = un tag `vX.Y.Z`, que les utilisateurs citent dans leur `.mcp.json`. La même
  version figure dans `pyproject.toml` et `.claude-plugin/plugin.json`.

## Règles du projet

- **Aucune dépendance hors `mcp`** : bibliothèque standard seulement.
- **Jamais d'exécution de code venant du modèle.** `render` n'appelle que les méthodes de la
  liste blanche `AUTORISEES` (`croquiste/__init__.py`).
- **Tout texte et toute valeur du modèle sont contrôlés** : texte échappé (`html.escape`),
  nombres et couleurs validés (`_n`, `_c` dans `croquiste/primitives.py`) avant d'entrer dans
  la page.
- **Page autonome** : aucune ressource externe (CDN, police, image en ligne).
- **Rien sur stdout** : le flux stdio est réservé au protocole MCP.
- **Projet générique** : aucun contenu propre à un projet client (noms, écrans, données).
- **Un seul emplacement d'écriture** : `render` n'écrit que dans `croquiste/maquettes/` du
  dossier courant.
- **Le hook ne bloque jamais par erreur de lecture** : `croquiste/garde.py` laisse passer toute
  entrée qu'il ne comprend pas.

## Plugin Claude Code

Le dépôt est aussi un marketplace : `.claude-plugin/marketplace.json` et `plugin.json` (serveur
MCP), `hooks/hooks.json` (hook `PreToolUse` qui appelle `croquiste-garde`), `skills/` (marches à
suivre, dont `depuis-ecran` pour une maquette à partir d'une capture). Pour l'essayer
depuis votre copie locale :

```text
/plugin marketplace add <chemin du dépôt>
/plugin install croquiste@croquiste
```

## Ajouter une primitive

1. Une méthode dans `Dessin` (`croquiste/primitives.py`), avec une docstring d'une ligne :
   elle apparaît telle quelle dans la description de l'outil lue par les modèles.
2. Son nom dans `AUTORISEES` (`croquiste/__init__.py`).
3. Un test dans `tests/test_primitives.py`, dont un cas de valeur refusée.
4. Une ligne dans le tableau des primitives du `README.md`.

## Pull request

- Tests verts : `uv run python -m unittest discover -s tests`.
- Ouvrez la page produite dans un navigateur et vérifiez le rendu.
- Messages de commit au format [Conventional Commits](https://www.conventionalcommits.org/fr/)
  (`feat:`, `fix:`, `docs:`…), en français.
- Une pull request = un sujet.

En contribuant, vous acceptez que votre contribution soit publiée sous la [licence MIT](LICENSE).
