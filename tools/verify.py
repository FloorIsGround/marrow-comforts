#!/usr/bin/env python3
"""Verify the source, pack both layers and rebuild from just those files."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"
ORIGINALS = {
    "LICENSE-UPSTREAM": "76673eefd330bf57418d1688204b38b33912546e698dfb8940b8dbb7e3d85770",
    "COPYING": "8b1ba204bb69a0ade2bfcf65ef294a920f6bb361b317dba43c7ef29d96332b9b",
    "COPYING.LESSER.txt": "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118",
}
MC = "26.4.1"
CAPS = {"WorldRead", "WorldWrite", "Hud", "Save", "Net", "Render"}
GEAR = {"comforts:rope_and_nail"} | {
    "comforts:" + kind + "_" + color
    for kind in ("sleeping_bag", "hammock")
    for color in ("white orange magenta light_blue yellow lime pink gray "
                  "light_gray cyan purple blue brown green red black").split()
}
TABLES = {"block": GEAR, "item": GEAR, "creative_tab": {"comforts:camp"},
          "state_prop": {"comforts:part", "comforts:portable", "comforts:connected"}}


def require(value, message):
    if not value:
        raise SystemExit(message)


def inputs():
    subprocess.run([sys.executable, ROOT / "tools" / "generate.py", "--check"], check=True)
    for name in [*ORIGINALS, "LICENSE", "NOTICE"]:
        data = (ROOT / name).read_bytes()
        require(data == (MOD / name).read_bytes(), "Conflicting notices in " + name)
        if name in ORIGINALS:
            require(hashlib.sha256(data).hexdigest() == ORIGINALS[name], "Upstream notice changed")
    with (ROOT / "docs/resources.tsv").open(encoding="utf-8") as source:
        art = list(csv.DictReader(source, delimiter="\t"))
    actual = {path.relative_to(MOD).as_posix() for path in MOD.rglob("*.png")}
    require(len(art) == 70 and len(actual) == 67 and {r["path"] for r in art} == actual | set(ORIGINALS),
            "Unexpected textures or notices")
    for row in art:
        data = (MOD / row["path"]).read_bytes()
        blob = b"blob %d\0" % len(data) + data
        require(hashlib.sha256(data).hexdigest() == row["sha256"] and
                hashlib.sha1(blob, usedforsecurity=False).hexdigest() == row["blob"], row["path"])
        if row["path"] in ORIGINALS:
            continue
        edge = 64 if "/block/" in row["path"] and row["path"].count("/") == 5 else 16
        require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == (edge, edge),
                "Wrong size " + row["path"])
    assets = MOD / "assets/comforts"
    referenced = {texture.removeprefix("comforts:")
                  for model in (assets / "models").rglob("*.json")
                  for texture in json.loads(model.read_bytes()).get("textures", {}).values()
                  if texture.startswith("comforts:")}
    supplied = {p.relative_to(assets / "textures").with_suffix("").as_posix()
                for p in (assets / "textures").rglob("*.png")}
    require(referenced == supplied and len(supplied) == 67, "Missing or unused texture")
    require(not any(p.is_symlink() for p in MOD.rglob("*")), "Symlink in the mod tree")
    print("Verified all 67 model textures, original blob IDs and complete notices", flush=True)


def tables(report):
    records = {t["name"]: t["ids"] for t in report["tables"] if t["count"]}
    require(records.keys() == TABLES.keys(), "Unexpected exported table")
    for name, values in TABLES.items():
        require(set(records[name]) == values and len(records[name]) == len(values), "Unexpected " + name)
    return records


def verify(output):
    require(output != ROOT and ROOT not in output.parents, "Use a fresh directory outside this checkout")
    output.mkdir(parents=True)
    for program, version in [("marrow", "0.3.26"), ("blood", "0.0.26")]:
        reported = subprocess.check_output([program, "--version"], text=True)
        require(reported.split()[:2] == [program, version], f"Expected {program} {version}")
    source, layers, unpacked = (output / name for name in ["source", "layers", "unpacked"])
    shutil.copytree(MOD, source)
    db = ["--db", output / "db"]
    sandbox = ["--sandbox", "--check-sides"]
    subprocess.run(["marrow", "check", source, "--blood", "--sandbox", "--strict-wiring",
                    "--check-textures", "--check-animations", *db], check=True)

    def report(name, *command):
        path = output / (name + ".json")
        with path.open("wb") as log:
            subprocess.run(["marrow", *command, "--json"], check=True, stdout=log)
        data = json.loads(path.read_bytes())
        require(data["ok"], name + " failed")
        return data

    tests = report("tests", "test", source, *db)
    require(tests["picked"] == tests["passed"] > 0 and not tests["skipped"] and not tests["refused"],
            "Tests skipped, refused or failed")
    print(f'{tests["passed"]} tests passed', flush=True)
    bundle = report("pack", "pack", source, "--no-shrink", "-o", layers, *db)
    require(sorted(layer["kind"] for layer in bundle["layers"]) == ["assets", "code"], "Expected both layers")
    require(bundle["exported_content_mcnt"] == ["content.mcnt"], "Missing generated root content")
    expected = {p.relative_to(MOD).as_posix() for p in MOD.rglob("*") if p.is_file()}
    remaining = expected | {"content.mcnt"}
    unpacked.mkdir()
    for layer in bundle["layers"]:
        name, digest = layer["file"], layer["blake3"]
        is_code = layer["kind"] == "code"
        want = "comforts-0.1.0.marrow" if is_code else f"comforts-assets-{digest[:8]}.zip"
        require(name == want and re.fullmatch("[a-f0-9]{64}", digest), "Unexpected layer name or digest")
        path = layers / name
        size = path.stat().st_size
        require(size == layer["size"] <= (64 if is_code else 128) * 1024**2, "Layer size")
        if shutil.which("b3sum"):
            require(subprocess.check_output(["b3sum", path], text=True).split()[0] == digest, "Layer hash")
        with ZipFile(path) as archive:
            require(len(archive.infolist()) == layer["entries"] <= (4096 if is_code else 65534), "Entry count")
            for entry in archive.infolist():
                key = entry.filename
                require(key in remaining, "Unknown or duplicate file " + key)
                remaining.remove(key)
                require(is_code != key.startswith(("assets/", "data/")), "Wrong layer " + key)
                data = archive.read(entry)
                if key != "content.mcnt":
                    require(data == (MOD / key).read_bytes(), "File changed during packaging " + key)
                target = unpacked / key
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        print(name, size, digest, flush=True)
    require(not remaining, f"Missing source, notice or resource files {sorted(remaining)}")
    code = next(v for v in bundle["layers"] if v["kind"] == "code")
    index = report("source-inspect", "inspect", layers / code["file"], "--content")
    manifest = index["manifest"]
    require(index["blake3"] == code["blake3"] and manifest["id"] == "comforts" and
            manifest["mc"] == [MC] and manifest["side"] == "Both" and manifest["version"] == "0.1.0"
            and manifest["namespaces"] == ["comforts"]
            and set(re.findall(r"\.(\w+)", manifest["caps"])) == CAPS, "Manifest mismatch")
    (exported,) = index["content_mcnt"]
    require(exported["valid_data_only"], "Invalid content data")
    source_tables = tables(exported)
    native = output / "comforts.clot"
    subprocess.run(["marrow", "fuse", "--compile", unpacked, "--mc", MC, "--release",
                    "--no-export-content", *sandbox, "-o", native, *db], check=True)
    result = report("native-inspect", "inspect", native, "--content")
    require(result["digest_ok"] and result["mod_count"] == 1 and result["mods"][0]["id"] == "comforts",
            "Rebuilt package identity or digest mismatch")
    compiled = result["mods"][0]
    require(result["marrow_version"] == "0.3.26" and result["mc"] == MC and not result["class_patches"]
            and compiled["version"] == manifest["version"] and compiled["side"] == "both"
            and set(re.findall(r"\.(\w+)", compiled["caps"])) == CAPS, "Compiled manifest changed")
    require(tables(result["content"]) == source_tables, "Compiled definitions changed")
    require(result["mrcp2"] == 65 and result["mmdl"] == 132 and result["mtag"] == 5
            and result["mloc2"] == len(json.loads((MOD / "assets/comforts/lang/en_us.json").read_bytes())),
            "Recipe, model, tag or text export changed")
    print("Verified", {name: len(rows) for name, rows in source_tables.items()}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Also build in this new scratch directory")
    args = parser.parse_args()
    inputs()
    if args.out:
        verify(args.out.resolve())
