import json, os, re, shutil, signal, subprocess, uuid
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory, abort

BASE = Path(__file__).parent
DIRS = {"video": BASE/"data/videos", "sound": BASE/"data/sounds", "scene": BASE/"data/scenes"}
for d in DIRS.values():
    d.mkdir(parents=True, exist_ok=True)

ALLOWED = {"video": {".mp4"}, "sound": {".mp3", ".wav", ".ogg", ".m4a"}}
app = Flask(__name__, static_folder="static", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024
player = None


def safe(name):
    return re.sub(r"[^\w.\- ]", "_", Path(name).name)


def player_env():
    env = os.environ.copy()
    runtime = f"/run/user/{os.getuid()}"
    env["XDG_RUNTIME_DIR"] = runtime
    env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime}/bus"
    env["WAYLAND_DISPLAY"] = "wayland-0"
    if Path(runtime, "wayland-0").exists():
        env["WAYLAND_DISPLAY"] = "wayland-0"
    else:
        env["DISPLAY"] = ":0"
    return env


def stop_player():
    global player
    if player and player.poll() is None:
        try:
            os.killpg(player.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    player = None


def launch(cmd):
    global player
    stop_player()
    player = subprocess.Popen(cmd, env=player_env(), start_new_session=True)


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/catalog")
def catalog():
    scenes = [json.loads(p.read_text()) for p in sorted(DIRS["scene"].glob("*.json"))]
    names = lambda k: sorted(p.name for p in DIRS[k].iterdir() if p.is_file())
    return jsonify(scenes=scenes, sounds=names("sound"), videos=names("video"))


@app.post("/api/upload/<kind>")
def upload(kind):
    if kind not in ALLOWED:
        abort(404)
    f = request.files.get("file")
    if not f:
        abort(400)
    name = safe(f.filename)
    if Path(name).suffix.lower() not in ALLOWED[kind]:
        abort(400, "Format non accepté")
    f.save(DIRS[kind] / name)
    return jsonify(ok=True, name=name)


@app.post("/api/scenes")
def create_scene():
    body = request.get_json(silent=True) or {}
    sid = uuid.uuid4().hex[:8]
    scene = {"id": sid, "name": body.get("name") or "Nouvelle scène",
             "trigger": "", "loop_video": True, "loop_audio": False,
             "volume": 100, "items": [], "sounds": []}
    (DIRS["scene"] / f"{sid}.json").write_text(json.dumps(scene, ensure_ascii=False, indent=2))
    return jsonify(scene)


def quad_of(i):
    q = i.get("quad") or [[i["x"], i["y"]], [i["x"] + i["w"], i["y"]],
                          [i["x"] + i["w"], i["y"] + i["h"]], [i["x"], i["y"] + i["h"]]]
    if len(q) != 4:
        abort(400)
    return [[max(-100.0, min(200.0, float(x))), max(-100.0, min(200.0, float(y)))] for x, y in q]


def scene_path(sid):
    return DIRS["scene"] / f"{safe(sid)}.json"


def load_scene(sid):
    p = scene_path(sid)
    if not p.exists():
        abort(404)
    return json.loads(p.read_text())


@app.get("/api/scenes/<sid>")
def get_scene(sid):
    return jsonify(load_scene(sid))


@app.put("/api/scenes/<sid>")
def save_scene(sid):
    load_scene(sid)
    b = request.get_json(force=True)
    scene = {
        "id": safe(sid), "name": str(b.get("name", "Scène"))[:60],
        "trigger": str(b.get("trigger", "")).strip()[:40],
        "loop_video": bool(b.get("loop_video", True)),
        "loop_audio": bool(b.get("loop_audio", False)),
        "volume": max(0, min(100, int(b.get("volume", 100)))),
        "items": [{"video": safe(i["video"]), "quad": quad_of(i)} for i in b.get("items", [])],
        "sounds": [{"file": safe(x["file"]), "start": max(0.0, float(x.get("start", 0)))}
                   for x in b.get("sounds", [])],
    }
    scene_path(sid).write_text(json.dumps(scene, ensure_ascii=False, indent=2))
    return jsonify(scene)


def play_scene(sid):
    exe = shutil.which("chromium") or shutil.which("chromium-browser")
    if not exe:
        abort(500, "Chromium introuvable")
    launch([exe, "--kiosk", "--ozone-platform=wayland", "--noerrdialogs", "--disable-infobars",
            "--autoplay-policy=no-user-gesture-required", "--password-store=basic",
            "--user-data-dir=/tmp/aurora-chromium",
            f"http://localhost:8080/player.html?id={sid}"])


@app.post("/api/scenes/<sid>/play")
def play(sid):
    load_scene(sid)
    play_scene(safe(sid))
    return jsonify(ok=True)


@app.route("/api/trigger/<name>", methods=["GET", "POST"])
def trigger(name):
    for p in DIRS["scene"].glob("*.json"):
        sc = json.loads(p.read_text())
        if sc.get("trigger") == name:
            play_scene(sc["id"])
            return jsonify(ok=True, scene=sc["name"])
    abort(404)


@app.delete("/api/<kind>/<name>")
def delete(kind, name):
    if kind not in DIRS:
        abort(404)
    name = safe(name)
    path = DIRS[kind] / (f"{name}.json" if kind == "scene" else name)
    if path.exists():
        path.unlink()
    return jsonify(ok=True)


@app.get("/media/<kind>/<name>")
def media(kind, name):
    if kind not in ("video", "sound"):
        abort(404)
    return send_from_directory(DIRS[kind], safe(name))


@app.post("/api/preview")
def preview():
    name = safe((request.get_json(silent=True) or {}).get("video", ""))
    path = DIRS["video"] / name
    if not path.exists():
        abort(404)
    launch(["mpv", "--fs", "--loop=inf", "--no-terminal", str(path)])
    return jsonify(ok=True)


@app.post("/api/stop")
def stop():
    stop_player()
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
