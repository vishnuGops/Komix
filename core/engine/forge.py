"""Start a private Forge and generate panels through its API."""
import base64
import json
import subprocess
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from project import ROOT, ComixError

RUNTIME = ROOT / ".runtime"


def call(cfg, path, body=None, timeout=10):
    req = urllib.request.Request(f"http://127.0.0.1:{cfg['forge']['port']}{path}",
                                 json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def is_up(cfg):
    try:
        call(cfg, "/sdapi/v1/sd-models", timeout=3)
        return True
    except (OSError, ValueError):
        return False


@contextmanager
def running(cfg):
    """Reuse a running Forge, or start one and stop it afterwards."""
    if is_up(cfg):
        yield None
        return
    f = cfg["forge"]
    root = Path(f["root"])
    python = root / "venv/Scripts/python.exe"
    if not python.exists():
        raise ComixError(f"Forge not found at {root}. Fix [forge] root in core/config.toml")
    RUNTIME.mkdir(exist_ok=True)
    # Forge saves API overrides into its settings file, so give it a copy and leave the real config.json alone.
    settings = RUNTIME / "forge-settings.json"
    options = json.loads((root / "config.json").read_text(encoding="utf-8"))
    options["auto_launch_browser"] = "Disable"  # nobody looks at the web page here; a browser only costs memory
    settings.write_text(json.dumps(options, indent=4), encoding="utf-8")
    cmd = [str(python), "launch.py", "--api", "--port", str(f["port"]), "--ui-settings-file", str(settings), "--skip-prepare-environment", *f["args"]]
    log = RUNTIME / "forge.log"
    print("Starting Forge...", flush=True)
    with log.open("w", encoding="utf-8") as out:
        p = subprocess.Popen(cmd, cwd=root, stdin=subprocess.DEVNULL, stdout=out, stderr=out)
        try:
            for _ in range(150):
                if p.poll() is not None:
                    raise ComixError(f"Forge stopped while starting. See {log}")
                if is_up(cfg):
                    break
                time.sleep(2)
            else:
                raise ComixError(f"Forge did not start in 5 minutes. See {log}")
            yield p
        finally:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)


def request_body(ep, panel, box, seed):
    s, f = ep.cfg["sampling"], ep.cfg["forge"]
    w, h = ep.gen_size(box)
    body = dict(prompt=ep.prompt(panel), negative_prompt=s["negative"], width=w, height=h, seed=seed, steps=s["steps"], cfg_scale=s["cfg"],
                sampler_name=s["sampler"], scheduler=s["scheduler"], save_images=False, override_settings_restore_afterwards=False,
                override_settings={"sd_model_checkpoint": f["checkpoint"],
                                   "forge_additional_modules": [str(Path(f["root"]) / "models" / m) for m in f["modules"]]})
    if "shift" in s:
        body["distilled_cfg_scale"] = s["shift"]  # Forge's API uses this one field for a model's shift
    return body


def check_models(ep):
    f = ep.cfg["forge"]
    models = Path(f["root"]) / "models"
    need = [models / "Stable-diffusion" / f["checkpoint"], *(models / m for m in f["modules"])]
    loras = dict(ep.cfg["style"]["loras"])
    for c in ep.cast.values():
        loras.update(c.get("loras", {}))
    need += [models / "Lora" / f"{n}.safetensors" for n in loras]
    if missing := [str(p) for p in need if not p.exists()]:
        raise ComixError("Missing model files:\n  - " + "\n  - ".join(missing))


def generate(ep, jobs):
    """jobs: list of (path, request body). Each image gets a .json with the exact request."""
    check_models(ep)
    with running(ep.cfg):
        for n, (path, body) in enumerate(jobs, 1):
            t = time.time()
            try:
                r = call(ep.cfg, "/sdapi/v1/txt2img", body, timeout=1200)
            except urllib.error.HTTPError as e:
                raise ComixError(f"Forge refused {path.stem}: {e.read().decode(errors='replace')[:500]}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(base64.b64decode(r["images"][0]))
            path.with_suffix(".json").write_text(json.dumps(body, indent=1), encoding="utf-8")
            print(f"[{n}/{len(jobs)}] {path.name}  {body['width']}x{body['height']}  {time.time() - t:.0f}s", flush=True)
