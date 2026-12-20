---
name: depuis-ecran
description: Fait une maquette croquiste à partir d'un écran existant, soit une capture d'écran fournie, soit l'application du projet lancée (app web ou client lourd), avec ou sans la capture d'origine jointe. À utiliser pour « maquette depuis cette capture », « fais la maquette de l'écran actuel », « reproduis l'écran de l'appli », « screenshot vers maquette ».
---

# Maquette depuis un écran existant

But : un seul appel à l'outil `render` de croquiste, qui contient :
- un wireframe fidèle à l'écran, dessiné avec les primitives dans un cadre à x = 0 ;
- la capture d'origine dans un second cadre « Capture » à x = 1400 :
  `{"fn": "image", "args": [1400, 0, "croquiste/captures/<nom>.png", 1280, 800]}`.

Option **sans capture** : si l'utilisateur demande le wireframe seul (« sans la capture », « juste la maquette »), pas de cadre « Capture » ni d'`image` : la page reste légère. Sinon, la capture est jointe. La capture est quand même prise à l'étape 1 : il faut la regarder pour dessiner.

`<nom>` est un nom court (lettres, chiffres, `-`, `_`), le même pour la capture et pour la maquette.

## 1. Obtenir la capture dans `croquiste/captures/<nom>.png`

Créer le dossier `croquiste/captures/` à la racine du projet s'il manque.

### Image fournie par l'utilisateur
- C'est un fichier : le copier dans `croquiste/captures/<nom>.png` (ou garder son extension `.jpg`, `.webp`, `.gif`).
- L'image est seulement collée dans la conversation, sans fichier : faire le wireframe seul, sans `image`, et le dire.

### App web
1. Si l'application ne tourne pas, la lancer avec la commande habituelle du projet (README, `package.json`, `launchSettings.json`…), en arrière-plan. Attendre ensuite que l'URL réponde.
2. Capturer avec Chrome ou Edge en headless. Le chemin de sortie doit être absolu, et `--user-data-dir` doit pointer vers un dossier temporaire neuf :
   ```
   <navigateur> --headless=new --hide-scrollbars --window-size=1280,800 --user-data-dir=<dossier temporaire> --screenshot=<chemin absolu>/croquiste/captures/<nom>.png <url>
   ```
   Où trouver le navigateur :
   - Windows : `C:\Program Files\Google\Chrome\Application\chrome.exe`, `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe` ;
   - macOS : `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`, `/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge` ;
   - Linux : `google-chrome`, `chromium`, `chromium-browser`, `microsoft-edge`.
3. Si un outil de navigateur est disponible (navigateur intégré, Chrome), il peut servir à trouver le bon écran et son URL. La capture jointe reste celle de la commande headless.
4. Si l'écran est derrière une connexion, la capture headless montrera la page de connexion. Le dire, puis demander une capture à l'utilisateur ou une URL accessible.

### Client lourd

**Demander d'abord l'autorisation à l'utilisateur**, dès qu'il faut prendre la main sur le PC : lancer l'application, mettre sa fenêtre au premier plan, capturer l'écran, utiliser computer use ou cliquer dans l'application. La demande dit ce qui sera lancé et ce qui sera capturé. Sans accord explicite, ne rien faire et proposer à l'utilisateur de fournir lui-même une capture.

Avec l'accord :
1. Lancer l'application (commande du projet, ou exécutable déjà construit) et attendre que sa fenêtre apparaisse.
2. Capturer la fenêtre selon le système.

**Windows** (PowerShell, remplacer `<processus>` par le nom du processus, sans `.exe`) :
```powershell
$p = Get-Process -Name '<processus>' | Where-Object MainWindowHandle -ne 0 | Select-Object -First 1
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class Fenetre {
  [StructLayout(LayoutKind.Sequential)] public struct Rect { public int L, T, R, B; }
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out Rect r, int t);
}
'@
[Fenetre]::SetProcessDPIAware() | Out-Null
[Fenetre]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 500
$r = New-Object Fenetre+Rect
[Fenetre]::DwmGetWindowAttribute($p.MainWindowHandle, 9, [ref]$r, 16) | Out-Null  # 9 : bornes visibles
$img = New-Object System.Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T)
[System.Drawing.Graphics]::FromImage($img).CopyFromScreen($r.L, $r.T, 0, 0, $img.Size)
New-Item -ItemType Directory -Force croquiste\captures | Out-Null
$img.Save("$PWD\croquiste\captures\<nom>.png", [System.Drawing.Imaging.ImageFormat]::Png)
```

**macOS** (remplacer `<Application>` par le nom de l'application) :
```bash
osascript -e 'tell application "<Application>" to activate'; sleep 1
read X Y W H < <(osascript -e 'tell application "System Events" to tell (first process whose frontmost is true) to get (position of front window) & (size of front window)' | tr -d ',')
mkdir -p croquiste/captures && screencapture -x -R"$X,$Y,$W,$H" croquiste/captures/<nom>.png
```
macOS peut demander l'autorisation « Enregistrement de l'écran » pour le terminal : l'utilisateur doit l'accorder lui-même.

**Linux** :
- X11 : `mkdir -p croquiste/captures && import -window "$(xdotool search --onlyvisible --name '<titre>' | head -1)" croquiste/captures/<nom>.png` (paquets ImageMagick et xdotool) ;
- Wayland GNOME : `gnome-screenshot -w -f croquiste/captures/<nom>.png`, la fenêtre étant au premier plan ;
- autre Wayland : `grim croquiste/captures/<nom>.png` (écran entier). Si aucun outil n'est installé, demander une capture à l'utilisateur.

Si l'outil computer use est disponible et autorisé, il peut servir à voir l'écran et à naviguer dans l'application. La capture jointe reste celle des commandes ci-dessus.

## 2. Regarder la capture

Lire l'image avec l'outil de lecture de fichiers. Relever la mise en page, les textes exacts, les boutons, les tableaux et les couleurs principales.

## 3. Dessiner

Un seul `render` avec le nom `<nom>` :
- `frame(0, "<titre de l'écran>")`, puis le wireframe, sur une base de 1280 × 800 : mêmes zones, mêmes libellés, mêmes colonnes de tableau ;
- sauf option sans capture : `frame(1400, "Capture", "<source : fichier, URL ou application>")`, puis `image(1400, 0, "croquiste/captures/<nom>.png", 1280, 800)`.

Les proportions de la capture sont gardées dans la boîte 1280 × 800.

Plusieurs écrans dans la même page : une rangée par écran, à y = 0, 1000, 2000… Le wireframe va dans `frame(0, "<titre>", y=<y>)`, et la capture (sauf option sans capture) dans `frame(1400, "Capture <titre>", "<source>", y=<y>)` avec `image(1400, <y>, "croquiste/captures/<nom de l'écran>.png", 1280, 800)`. Les titres de cadre doivent rester uniques. Au-delà de quelques écrans, proposer l'option sans capture : chaque capture alourdit la page.

## 4. Ranger

Arrêter le serveur de dev ou l'application que cette marche à suivre a lancés, et pas les autres. Donner à l'utilisateur le lien `file:///…` renvoyé par render.
