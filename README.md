# Aurora Scènes

Prototype de projection de scènes pilotée par un Raspberry Pi.
On ouvre une page web (depuis un iPad, un téléphone ou un ordinateur), on compose des **scènes**
(animations vidéo positionnées et déformées pour épouser le sol, plus des sons), et le Raspberry les
**projette en HDMI** vers un vidéoprojecteur. Une scène peut aussi être déclenchée à distance par une
adresse web (pour Home Assistant, par exemple, à partir d'un capteur de mouvement).

## Matériel du prototype

- Raspberry Pi 2 Model B v1.1 (1 Go de RAM, pas de Wi-Fi intégré : Ethernet ou clé Wi-Fi USB)
- Vidéoprojecteur Magcubic HY300 branché en HDMI
- Carte microSD de 16 Go minimum (32 Go si beaucoup de vidéos)

## Installation sur un nouveau Raspberry

### 1. Système

1. Installer **Raspberry Pi Imager** sur un ordinateur.
2. Choisir **Raspberry Pi OS (32 bits) avec bureau** (testé : Debian 13 « trixie », architecture armhf).
3. Dans les réglages avancés : nom d'hôte, utilisateur et mot de passe, **SSH activé**, Wi-Fi si clé USB.
4. Écrire la carte, démarrer le Raspberry et le brancher au projecteur en HDMI.

Le bureau est nécessaire : la projection utilise Chromium en plein écran dans la session graphique.

### 2. Récupérer le projet et installer

```
git clone https://github.com/clementverger92-cmd/Aurora-Scenes.git
cd Aurora-Scenes
bash install.sh
sudo reboot
```

Le script `install.sh` fait tout automatiquement :

| Étape | Détail |
|---|---|
| Paquets | `python3-flask` (serveur web), `mpv` (test de lecture d'une vidéo), `chromium` (lecture des scènes), `git` |
| Connexion auto | active l'ouverture automatique du bureau au démarrage (`raspi-config`, option B4) |
| Service | installe `aurora.service` avec ton nom d'utilisateur et le bon dossier, puis le démarre |

Au redémarrage, le serveur est lancé tout seul.

### 3. Utiliser

Trouver l'adresse du Raspberry : `hostname -I`, puis ouvrir `http://ADRESSE:8080`.
Conseil : réserver une adresse IP fixe pour le Raspberry dans la box, pour que l'adresse ne change pas.

Des médias de test sont fournis dans `exemples/` (`fleche_wc_complete.mp4`, `carillon.wav`) :
les charger depuis la page du catalogue.

### Installation manuelle (sans `install.sh`)

```
sudo apt update
sudo apt install -y python3-flask mpv chromium git
sudo raspi-config nonint do_boot_behaviour B4
cd ~/Aurora-Scenes && python3 server.py        # test
```

Pour le démarrage automatique, copier `aurora.service` dans `/etc/systemd/system/`, adapter les lignes
`User=` et `WorkingDirectory=`, puis `sudo systemctl enable --now aurora`.
Si `chromium` n'existe pas, installer `chromium-browser` (le code reconnaît les deux noms).

## Utilisation de l'interface

**Catalogue (page d'accueil)**
- Carrousel de scènes : toucher une scène l'ouvre dans l'éditeur ; « Créer scène » en crée une nouvelle.
- Éléments sonores : « Ajouter un son » (.wav, .mp3, .ogg, .m4a). Le lecteur intégré joue sur l'appareil qui consulte la page.
- Animations : « Charger vidéo .mp4 ». Toucher une animation la projette en boucle pour test ; la barre « Arrêter » en bas coupe la projection.

**Éditeur de scène**
- « + Animation » ajoute une vidéo du catalogue dans la scène.
- Toucher une animation la sélectionne : la glisser la déplace, les 4 ronds blancs déforment chaque coin
  (pour épouser le sol), les curseurs **Taille** et **Orientation** agissent autour du centre.
- Paramètres : nom, **trigger** (mot-clé de déclenchement à distance), mode boucle vidéo.
- Timeline sonore : chaque son a un temps de départ en secondes ; mode boucle audio ; niveau sonore.
- Boutons : Enregistrer, ▶ Projeter (enregistre puis projette), ■ Arrêter, Supprimer la scène.

## Déclenchement à distance

Une scène dont le trigger est `mouvement_salon` se lance avec :

```
http://ADRESSE:8080/api/trigger/mouvement_salon        (GET ou POST)
```

Exemple côté Home Assistant (non testé à ce jour) :

```yaml
rest_command:
  aurora_scene:
    url: "http://ADRESSE:8080/api/trigger/mouvement_salon"
    method: post
```

à appeler depuis une automatisation déclenchée par le capteur de mouvement Zigbee.

## Architecture

```
Aurora-Scenes/
├── server.py          Serveur web Flask (API + lancement de la projection)
├── aurora.service     Service systemd (démarrage automatique)
├── install.sh         Script d'installation
├── static/
│   ├── index.html     Catalogue (scènes, sons, animations)
│   ├── editor.html    Éditeur de scène
│   ├── player.html    Page jouée en plein écran sur le projecteur
│   └── quad.js        Calcul de la déformation 4 coins
├── exemples/          Médias de test
└── data/              (non versionné) vidéos, sons et scènes de l'utilisateur
    ├── videos/  sounds/  scenes/
```

Fonctionnement : le navigateur de l'iPad appelle l'API de `server.py`. Pour projeter, `server.py` lance
**Chromium en plein écran** sur la sortie HDMI du Raspberry, qui ouvre `player.html?id=<scène>`.
Cette page lit la scène (JSON) et joue les vidéos déformées et les sons, directement sur le Raspberry.

## Description du code

### `server.py`

| Fonction | Rôle |
|---|---|
| `safe(name)` | Nettoie un nom de fichier (évite les chemins dangereux) |
| `player_env()` | Prépare les variables d'environnement pour afficher sur l'écran du bureau (Wayland, bus de session) |
| `stop_player()` | Arrête le lecteur en cours (Chromium ou mpv) avec tout son groupe de processus |
| `launch(cmd)` | Arrête le lecteur actuel puis en lance un nouveau |
| `index()` | Sert la page d'accueil |
| `catalog()` | `GET /api/catalog` : liste des scènes, sons et vidéos |
| `upload(kind)` | `POST /api/upload/video` ou `/sound` : enregistre un fichier (formats contrôlés, 500 Mo max) |
| `create_scene()` | `POST /api/scenes` : crée une scène vide (fichier JSON) |
| `get_scene(sid)` / `save_scene(sid)` | `GET` / `PUT /api/scenes/<id>` : lit ou enregistre une scène (valeurs vérifiées) |
| `quad_of(item)` | Convertit un élément en 4 coins (rectangle des anciennes scènes converti automatiquement) |
| `scene_path`, `load_scene` | Chemin du fichier d'une scène, lecture (erreur 404 si absente) |
| `play_scene(sid)` | Lance Chromium en mode kiosque sur `player.html` |
| `play(sid)` | `POST /api/scenes/<id>/play` : projette une scène |
| `trigger(name)` | `/api/trigger/<nom>` : projette la scène dont le trigger correspond |
| `delete(kind, name)` | `DELETE /api/<video|sound|scene>/<nom>` : supprime un élément |
| `media(kind, name)` | `GET /media/<video|sound>/<nom>` : sert les fichiers |
| `preview()` | `POST /api/preview` : projette une vidéo seule avec mpv |
| `stop()` | `POST /api/stop` : coupe la projection |

Le serveur écoute sur le port **8080**.

### `static/index.html` (catalogue)

`load()` affiche les trois catalogues ; `up(kind, file)` envoie un fichier ; `play(f)` et `stopPlay()`
projettent ou arrêtent une vidéo de test ; `del(kind, name)` supprime un élément.

### `static/editor.html` (éditeur)

`init()` charge la scène et le catalogue ; `draw()` crée les éléments à l'écran ; `select(n)` sélectionne une
animation ; `buildOverlay()` affiche le contour et les 4 coins ; `update()` replace tout après un
changement ; `track()` gère le glisser au doigt ; `xform()` applique la rotation et la taille autour du centre ;
`addItem()` / `removeSel()` ajoutent ou retirent une animation ; `addSnd()` / `drawTl()` gèrent la timeline sonore ;
`save()`, `play()`, `stopP()`, `del()` appellent l'API.

### `static/player.html` (lecture)

Plein écran noir. Crée une vidéo par élément, la place avec `placeQuad()`, lance les sons après
leur temps de départ et gère le bouclage selon les paramètres de la scène.

### `static/quad.js`

`rectQuad(item)` convertit un ancien rectangle en 4 coins ; `quadTransform(w, h, quad)` calcule la
matrice CSS 3D qui étire un rectangle 1280×720 sur un quadrilatère quelconque ; `placeQuad(el, quad, W, H)`
l'applique à un élément (coins en % de la scène).

### Format d'une scène (`data/scenes/<id>.json`)

```json
{
  "id": "fa0a0b38", "name": "Flèche WC", "trigger": "mouvement_salon",
  "loop_video": true, "loop_audio": false, "volume": 100,
  "items":  [{"video": "fleche_wc_complete.mp4",
              "quad": [[10,10],[50,10],[50,50],[10,50]]}],
  "sounds": [{"file": "carillon.wav", "start": 0.5}]
}
```

`quad` : 4 coins (haut-gauche, haut-droit, bas-droit, bas-gauche) en % de la largeur et de la hauteur de la scène.

## Sauvegarde

- Le code se sauvegarde avec Git (`git add . && git commit && git push`).
- Le dossier `data/` n'est pas envoyé sur GitHub (`.gitignore`) : le copier séparément pour conserver
  vidéos, sons et scènes (par exemple `scp -r clement@ADRESSE:~/Aurora-Scenes/data .`).

## Dépannage

| Symptôme | Piste |
|---|---|
| « Projection lancée » mais rien à l'écran | `journalctl -u aurora -n 40 --no-pager` ; vérifier que le bureau est ouvert (connexion auto) |
| `Missing X server or $DISPLAY` | Chromium doit être lancé avec `--ozone-platform=wayland` (déjà le cas dans `server.py`) |
| Pas de son | Vérifier la sortie audio HDMI du Raspberry (le son est joué par le Raspberry, pas par l'iPad) |
| Lecture saccadée | Le Pi 2 est limité : vidéos en 720p H.264, courtes, peu d'animations simultanées |
| Chromium introuvable | `sudo apt install chromium` (ou `chromium-browser`) |
| Page inaccessible | `systemctl status aurora` ; vérifier l'adresse avec `hostname -I` |
| Échec de l'envoi d'un son | Formats acceptés : .wav .mp3 .ogg .m4a ; voir `journalctl -u aurora` |

Commandes utiles : `sudo systemctl restart aurora`, `sudo systemctl stop aurora`.

## Limites et suite prévue

- Pas d'authentification : à utiliser sur un réseau local de confiance uniquement.
- L'enregistrement de sons depuis le navigateur n'est pas disponible (le micro exige HTTPS).
- À faire : intégration Home Assistant / capteur Zigbee, allumage et extinction du projecteur
  (prise connectée, infrarouge ou ADB, selon le comportement du HY300).
