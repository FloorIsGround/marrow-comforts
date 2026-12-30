"""Recheck local Fleet artifacts against the requested scenarios. Keep raw artifacts private."""
from __future__ import annotations

import argparse
import binascii
import json
import re
import struct
from pathlib import Path

from client import ERRORS
from multiplayer import SERVER_DENY
from restart import AFTER, SETUP


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def png_size(path):
    # A matching signature and resolution alone also accept truncated transfers.
    data = memoryview(path.read_bytes())
    error = f"Invalid PNG {path.name}"
    require(data[:8] == b"\x89PNG\r\n\x1a\n", error)
    pos, dimensions, payload = 8, None, 0
    while pos + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + size + 8
        require(end + 4 <= len(data), error)
        crc, = struct.unpack_from(">I", data, end)
        require(binascii.crc32(data[pos + 4:end]) == crc, error)
        if dimensions is None:
            require(kind == b"IHDR" and size == 13, error)
            dimensions = struct.unpack_from(">II", data, pos + 8)
        elif kind == b"IDAT":
            payload += size
        elif kind == b"IEND":
            require(payload > 0 and size == 0 and end + 4 == len(data), error)
            return dimensions
        else:
            require(kind != b"IHDR", error)
        pos = end + 4
    raise ValueError(error)


def check_pictures(folder, names, size=None):
    actual = {p.name for p in folder.glob("*.png")} - {"contact_sheet.png"}
    require(actual == set(names) and len(actual) == len(names), f"Screenshot set differs at {folder}")
    for name in actual:
        width, height = png_size(folder / name)
        require(width > 0 and height > 0 and (size is None or size == (width, height)), f"Wrong size {name}")


def markers(log_file, expected, errors=ERRORS, launches=1):
    log = log_file.read_text(errors="replace")
    require(log.count("[Marrow/comforts INFO] Comforts 0.1.0 ready") == launches,
            f"Wrong number of Comforts launches in {log_file}")
    for error in errors:
        require(error not in log, f"{error} in {log_file}")
    # Match complete marker words from actual server output. For example,
    # CF_FIRST_SPAWN cannot also satisfy CF_FIRST.
    actual = set(re.findall(r"\[Server thread/INFO\].*?\b(CF_[A-Z0-9_]+)\s*$", log, re.M))
    missing = set(expected) - actual
    require(not missing, f"Missing server markers {sorted(missing)}")
    return len(set(expected))


def client(job, result, specs):
    driver = read(job / "report.json")
    require(driver["ok"] and driver["version"] == "26.4.1" and result["exit_code"] == 0, "Client failed")
    scenario, = driver["scenarios"]
    name = scenario["scenario"]
    spec = read(specs / (name + ".json.txt"))
    require(name == spec["id"] and spec["strict_input"] and spec["strict_logs"], "Strict scenario required")
    actions = scenario["total_steps"]
    require(actions == scenario["passed"] == len(scenario["results"]) and not scenario["failed"]
            and not scenario["skipped"] and scenario["aborted_at"] is None
            and all(r["ok"] and r["index"] == i for i, r in enumerate(scenario["results"])), "Incomplete client")
    require(actions == len(spec["steps"]) + len(spec["assertions"]) + 1
            and scenario["results"][-1]["kind"] == "strict_logs", "Client step count")
    shots = [s["save"] for s in spec["steps"] if s["type"] == "screenshot"]
    check_pictures(job, shots)
    signals = [s["text"].split()[-1] for s in spec["steps"] if " run say CF_" in s.get("text", "")]
    return actions, markers(job / "latest.log", signals)


def multiplayer(job, result, specs, gallery):
    server = result["server"]
    require(server["ready"] and server["exit_code"] == 0, "Server did not finish cleanly")
    sources = {p.name.removesuffix(".json.txt"): read(p) for p in specs.glob("*.json.txt")}
    require(set(result["clients"]) == set(sources) and sources, "Wrong multiplayer participants")
    if gallery:
        require(sources == {gallery["player"]: gallery["scenario"], **gallery["peers"]}, "Scene changed")
    require(not result["server_vanilla"] and result["client_clot"] == result["server_clot"],
            "Expected the same mod on both sides")
    signals, count, reboots = [], 0, 0
    for player, scene in sources.items():
        actor = job / "clients" / player
        proof = read(actor / "report.json")
        require(result["clients"][player] == proof and proof["ok"] and not proof["errors"]
                and proof["joins"] == proof["disconnects"] > 0 and not proof["trap_count"]
                and proof["exit_codes"] == [0] * proof["joins"], f"Incomplete session for {player}")
        require(proof["steps_total"] == proof["steps_passed"] == len(scene["steps"]), "Incomplete actor")
        reconnects = sum(step["type"] == "reconnect" for step in scene["steps"])
        require(proof["joins"] == 1 + reconnects, f"Session count changed for {player}")
        markers(actor / "latest.log", [], launches=proof["joins"])
        reboots += sum(step["type"] == "restart_server" for step in scene["steps"])
        count += proof["steps_passed"]
        shots = [s["file"] for s in scene["steps"] if s["type"] == "screenshot"]
        require(shots == scene["expect_shots"] and set(shots) == set(proof["screenshots"]), "Screenshots missing")
        check_pictures(actor, shots, (gallery["width"], gallery["height"]) if gallery else None)
        signals.extend(s["expect_log"].split()[-1] for s in scene["steps"] if s.get("expect_log"))
    return count, markers(job / "server" / "latest.log", signals, SERVER_DENY, reboots + 1)


def dedicated(job, result):
    require([stage["stage"] for stage in result["stages"]] == [1, 2], "Expected a two-stage restart")
    count = 0
    for stage, commands in zip(result["stages"], (SETUP, AFTER)):
        require(stage["ready"] and not stage["errors"] and not stage["skipped"] and stage["exit_code"] == 0,
                "Dedicated server failed")
        signals = [line.split()[-1] for line in commands if " run say CF_" in line]
        count += markers(job / f'latest-stage{stage["stage"]}.log', signals)
    return len(SETUP) + len(AFTER), count


def audit(root):
    root = root.resolve()
    specs = root / "scenarios"
    gallery = read(root / "case.json") if (root / "case.json").exists() else None
    summaries = [*root.glob("*Z-*/summary.json"), *root.glob("*/*Z-*/summary.json")]
    require(summaries, "No completed Fleet run in " + str(root))
    jobs = steps = checks = 0
    complete = set()
    for path in sorted(summaries):
        batch = read(path)
        require(batch["total"] == batch["passed"] == len(batch["results"]) > 0 and not batch["failed"],
                f"Incomplete batch {path.parent.name}")
        for row in batch["results"]:
            job = path.parent / row["host"] / row["job_id"]
            result = read(job / "result.json")
            require(row["job_id"] == result["run_id"] and row["kind"] == result["kind"]
                    and row["marrow_runtime"] == "0.3.26" and row["ok"] and row["host_result"] == result
                    and result["ok"] and not result["errors"], "Wrong runtime or incomplete job")
            if row["kind"] == "client":
                n, m = client(job, result, specs)
                complete.add(path.parent.parent.name)
            elif row["kind"] == "server":
                n, m = dedicated(job, result)
            elif row["kind"] == "multiplayer":
                n, m = multiplayer(job, result, specs, gallery)
            else:
                raise ValueError("Expected a gameplay scenario")
            jobs += 1
            steps += n
            checks += m
    if complete:
        requested = {p.name.removesuffix(".json.txt") for p in specs.glob("*.json.txt")}
        require(complete == requested, "Missing results for a requested client scene")
    return dict(jobs=jobs, steps=steps, server_markers=checks)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("outputs", type=Path, nargs="+", help="Output folders from the gameplay scripts")
    for output in ap.parse_args().outputs:
        print(output.name, json.dumps(audit(output)))
