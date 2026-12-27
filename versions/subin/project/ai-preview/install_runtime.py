"""Install a pinned, per-folder Windows inference runtime and model."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.parse import quote
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "runtime"
RUNTIME.mkdir(exist_ok=True)
HEADERS = {"User-Agent":"ssafy-local-llm-setup/1.0", "Accept":"application/json"}


def get_json(url):
    with urlopen(Request(url, headers=HEADERS), timeout=30) as r:
        return json.load(r)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url, target, expected_hash, expected_bytes):
    if target.exists():
        if digest(target) != expected_hash or target.stat().st_size != expected_bytes:
            raise RuntimeError(f"Existing file has wrong hash: {target.name}")
        return
    partial = target.with_name(target.name + ".part")
    print(f"Downloading {target.name} ({expected_bytes:,} bytes)", flush=True)
    with urlopen(Request(url, headers={"User-Agent": HEADERS["User-Agent"]}), timeout=60) as source:
        with partial.open("wb") as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)
    if digest(partial) != expected_hash or partial.stat().st_size != expected_bytes:
        raise RuntimeError(f"Downloaded file has wrong hash: {target.name}")
    partial.replace(target)
    print(f"Verified {target.name}", flush=True)


def unpack(path, target):
    target.mkdir(exist_ok=True)
    with ZipFile(path) as z:
        for entry in z.infolist():
            output = (target / entry.filename).resolve()
            if not output.is_relative_to(target.resolve()):
                raise RuntimeError("Unexpected path in runtime archive")
        z.extractall(target)
    return next(target.rglob("llama-server.exe")).relative_to(ROOT).as_posix()


def main():
    stronger = "--balanced" in sys.argv
    repo = ("lmstudio-community/Qwen3-4B-Instruct-2507-GGUF" if stronger
            else "ggml-org/Qwen3-1.7B-GGUF")
    revision = ("4edb920b6f14e3b9284d4502a6485103d72cde05" if stronger
                else "daeb8e2d528a760970442092f6bf1e55c3b659eb")
    tree = get_json("https://huggingface.co/api/models/" + repo + "/tree/" + revision + "?recursive=true")
    item = next(x for x in tree if x["path"].lower().endswith("q4_k_m.gguf"))
    model_url = "https://huggingface.co/" + repo + "/resolve/" + revision + "/" + quote(item["path"])
    model_path = RUNTIME / Path(item["path"]).name
    hashes = item["lfs"]
    if stronger:
        manifest = json.loads((RUNTIME/"INSTALL.json").read_text(encoding="utf-8"))
        fetch(model_url,model_path,hashes["oid"],item["size"])
        manifest.update(model=repo,model_file=model_path.relative_to(ROOT).as_posix(),
                        model_url=model_url,model_sha256=hashes["oid"],model_bytes=item["size"])
        (RUNTIME/"INSTALL-balanced.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
        return
    release = get_json("https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b12925")
    assets = release["assets"]
    cpu = next(a for a in assets if a["name"].endswith("bin-win-cpu-x64.zip"))
    vulkan = next((a for a in assets if a["name"].endswith("bin-win-vulkan-x64.zip")), None)
    choices = [("cpu",cpu)] + ([("vulkan",vulkan)] if vulkan else [])
    with ThreadPoolExecutor(max_workers=3) as pool:
        model_job = pool.submit(fetch,model_url,model_path,hashes["oid"],item["size"])
        jobs = [pool.submit(fetch, a["browser_download_url"], RUNTIME / a["name"],
                            a["digest"].split(":",1)[1], a["size"]) for _,a in choices]
        model_job.result()
        for f in jobs: f.result()
    installs = {name:unpack(RUNTIME / a["name"],RUNTIME / name) for name,a in choices}
    manifest = {"release":release["tag_name"],"release_url":release["html_url"],
                "model":repo,"model_file":model_path.relative_to(ROOT).as_posix(),
                "model_url":model_url,"model_sha256":hashes["oid"],"model_bytes":item["size"],
                "model_license":"Apache-2.0","backends":installs,
                "assets":[{"name":a["name"],"sha256":a["digest"],"bytes":a["size"],
                           "url":a["browser_download_url"]} for _,a in choices]}
    (RUNTIME/"INSTALL.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:manifest[k] for k in ("release","model_file","backends")}),flush=True)


if __name__=="__main__":
    main()
