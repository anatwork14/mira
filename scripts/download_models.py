#!/usr/bin/env python3
"""Resolve immutable public model locks, download with upstream integrity checks, verify offline.

No credentials, trust_remote_code, retries, or model execution. --resolve is an
explicit upstream pinning operation; archive/review its lock before --download.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
from urllib.request import build_opener, ProxyHandler, Request

REPOS = {"qwen": "ggml-org/Qwen3.5-0.8B-GGUF", "e5": "intfloat/multilingual-e5-small"}
E5_FILES = {"config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "sentencepiece.bpe.model", "modules.json", "sentence_bert_config.json", "1_Pooling/config.json", "config_sentence_transformers.json", "README.md"}


def digest(path, algorithm="sha256"):
    h = hashlib.new(algorithm)
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def location(root, name):
    rel = PurePosixPath(name)
    if rel.is_absolute() or ".." in rel.parts or "\\" in name:
        raise ValueError("unsafe artifact path")
    path = root / name
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("artifact escapes root")
    return path


def fetch_json(url):
    with build_opener(ProxyHandler({})).open(url, timeout=30) as response:
        return json.load(response)


def resolve(revisions):
    lock = {"format": 1, "models": {}}
    for key, repo in REPOS.items():
        revision = revisions.get(key) or "main"
        if revision != "main" and not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError("revision must be full commit SHA")
        info = fetch_json(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true")
        sha = info["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("missing immutable revision")
        entries = []
        for item in info["siblings"]:
            name = item["rfilename"]
            selected = name in E5_FILES if key == "e5" else bool(re.search(r"(?:Q4_K_M|Q8_0)\.gguf$", name, re.I)) and "mmproj" not in name.lower()
            if not selected:
                continue
            lfs = item.get("lfs") or {}
            entries.append({"path": name, "size": item["size"], "sha256": lfs.get("sha256"), "git_blob": item.get("blobId")})
        names = [e["path"] for e in entries]
        if key == "qwen" and any(sum(q.lower() in n.lower() for n in names) != 1 for q in ["Q4_K_M", "Q8_0"]):
            raise ValueError("exactly one GGUF per required quantization expected; inspect upstream files")
        if key == "e5" and not {"model.safetensors", "config.json", "modules.json", "tokenizer_config.json"} <= set(names):
            raise ValueError("required E5 artifacts missing")
        lock["models"][key] = {"repo": repo, "revision": sha, "files": entries}
    return lock


def download(lock, root):
    opener = build_opener(ProxyHandler({}))
    for key, model in lock["models"].items():
        if model["repo"] != REPOS[key] or not re.fullmatch(r"[0-9a-f]{40}", model["revision"]):
            raise ValueError("invalid pinned repository")
        for entry in model["files"]:
            path = location(root / key, entry["path"])
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_name(path.name + ".partial")
            url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{entry['path']}"
            with opener.open(Request(url), timeout=120) as response, temp.open("wb") as out:
                for block in iter(lambda: response.read(1024*1024), b""):
                    out.write(block)
            if temp.stat().st_size != entry["size"]:
                raise ValueError("artifact size mismatch: " + entry["path"])
            sha = digest(temp)
            if entry.get("sha256"):
                if sha != entry["sha256"]:
                    raise ValueError("SHA256 mismatch: " + entry["path"])
            else:
                # Regular Git files use their immutable Git blob identity upstream.
                h = hashlib.sha1(b"blob " + str(entry["size"]).encode() + b"\0")
                with temp.open("rb") as f:
                    for block in iter(lambda: f.read(1024*1024), b""):
                        h.update(block)
                if h.hexdigest() != entry.get("git_blob"):
                    raise ValueError("Git blob mismatch: " + entry["path"])
                entry["sha256"] = sha
            os.replace(temp, path)
    verify(lock, root)


def verify(lock, root):
    for key, model in lock["models"].items():
        if key not in REPOS or model["repo"] != REPOS[key] or not re.fullmatch(r"[0-9a-f]{40}", model["revision"]):
            raise ValueError("invalid lock")
        names = [entry["path"] for entry in model["files"]]
        if not names or len(names) != len(set(names)):
            raise ValueError("empty/duplicate artifact list")
        if key == "qwen" and any(sum(q.lower() in n.lower() for n in names) != 1 for q in ["Q4_K_M", "Q8_0"]):
            raise ValueError("required quantizations missing")
        if key == "e5" and not {"model.safetensors", "config.json", "modules.json", "tokenizer_config.json"} <= set(names):
            raise ValueError("required E5 artifacts missing")
        for entry in model["files"]:
            path = location(root / key, entry["path"])
            if not re.fullmatch(r"[0-9a-f]{64}", entry.get("sha256") or "") or not entry.get("sha256") or path.stat().st_size != entry["size"] or digest(path) != entry["sha256"]:
                raise ValueError("SHA256 verification failed: " + entry["path"])
    if set(lock["models"]) != set(REPOS):
        raise ValueError("incomplete model lock")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    action = p.add_mutually_exclusive_group(required=True)
    for flag in ["resolve", "download", "verify"]:
        action.add_argument("--"+flag, action="store_true")
    p.add_argument("--lock", type=Path, required=True)
    p.add_argument("--root", type=Path, default=Path("models"))
    p.add_argument("--qwen-revision")
    p.add_argument("--e5-revision")
    args = p.parse_args()
    if args.resolve:
        if args.lock.exists():
            p.error("refusing to replace existing lock; choose a new path for an update")
        lock = resolve({"qwen": args.qwen_revision, "e5": args.e5_revision})
    else:
        lock = json.loads(args.lock.read_text())
        (download if args.download else verify)(lock, args.root)
    if not args.verify:
        args.lock.parent.mkdir(parents=True, exist_ok=True)
        temp = args.lock.with_suffix(args.lock.suffix+".partial")
        temp.write_text(json.dumps(lock, indent=2, sort_keys=True)+"\n")
        os.replace(temp, args.lock)
    print(json.dumps({"action": "resolve" if args.resolve else "download" if args.download else "verify", "lock": str(args.lock), "status": "ok"}))


if __name__ == "__main__":
    main()
