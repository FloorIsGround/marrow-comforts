"""Check saved cross-chunk pairs across a full dedicated-server JVM restart."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from client import BAG, BASE, CLOTH, ROPE, FORBID

BED = (f"if block 15 -60 1 {BAG}[facing=east,part=foot,portable=true] "
       f"if block 16 -60 1 {BAG}[facing=east,part=head,portable=true]")
HUNG = (f"if block -2 -59 4 {ROPE}[facing=east,connected=true] "
        f"if block -1 -59 4 {CLOTH}[facing=east,part=foot] "
        f"if block 0 -59 4 {CLOTH}[facing=east,part=head] "
        f"if block 1 -59 4 {ROPE}[facing=west,connected=true]")
SETUP = [
    "forceload add -16 0 31 15",
    "difficulty peaceful",
    "fill -4 -61 0 19 -61 7 grass_block",
    f"setblock 15 -60 1 {BAG}[facing=east,part=foot,portable=true]",
    f"setblock 16 -60 1 {BAG}[facing=east,part=head,portable=true]",
    "fill -3 -60 4 -3 -57 4 oak_log",
    "fill 2 -60 4 2 -57 4 stone",
    f"setblock -1 -59 4 {CLOTH}[facing=east,part=foot]",
    f"setblock 0 -59 4 {CLOTH}[facing=east,part=head]",
    f"setblock -2 -59 4 {ROPE}[facing=east,connected=true]",
    f"setblock 1 -59 4 {ROPE}[facing=west,connected=true]",
    "setblock 9 -60 3 minecraft:barrel",
    "item replace block 9 -60 3 container.0 with comforts:sleeping_bag_lime 64",
    "item replace block 9 -60 3 container.1 with comforts:hammock_cyan 64",
    "item replace block 9 -60 3 container.2 with comforts:rope_and_nail 64",
    f"execute {BED} {HUNG} run say CF_SAVE_PAIRS",
    "save-all flush",
]
AFTER = [
    "forceload query 0 4",
    "forceload query 16 1",
    "time query day",
    f"execute {BED} {HUNG} run say CF_RESTORE_PAIRS",
    "execute if items block 9 -60 3 container.0 comforts:sleeping_bag_lime[count=64] "
    "if items block 9 -60 3 container.1 comforts:hammock_cyan[count=64] "
    "if items block 9 -60 3 container.2 comforts:rope_and_nail[count=64] run say CF_RESTORE_STACKS",
    "setblock 16 -60 1 air destroy",
    "setblock 2 -59 4 air",
    # An indirect pillow break settles on its partner's next scheduled
    # block tick. Allow that tick even on a cold or busy dedicated JVM.
    "time query day",
    "forceload query 15 1",
    "scoreboard objectives add camp dummy",
    "execute store result score #drops camp if entity @e[type=item]",
    "execute if score #drops camp matches 3 run say CF_SINGLE_DROPS",
    f"execute as @e[type=item] if items entity @s contents {BAG}[count=1] run say CF_BAG_RECOVERED",
    f"execute as @e[type=item] if items entity @s contents {ROPE}[count=1] run say CF_ROPE_RECOVERED",
    f"execute as @e[type=item] if items entity @s contents {CLOTH}[count=1] run say CF_CLOTH_RECOVERED",
    "execute if block 15 -60 1 air if block 16 -60 1 air run say CF_REMOVE_PAIR",
    f"execute if block -2 -59 4 {ROPE}[connected=false] if block -1 -59 4 air "
    "if block 0 -59 4 air if block 1 -59 4 air run say CF_REMOVE_CLOTH",
    "save-all flush",
]


def run(args):
    path = args.out.resolve()
    if path.exists():
        raise FileExistsError(path)
    command = ["marrow-fleet", "run", "--hosts", args.hosts, "--marrow-runtime", "0.3.26",
               "--mod", str(args.mod.resolve()), "--level-type", "flat", "--kind", "server",
               "--timeout", "365", "--cmd-delay", "1.0", "--post-cmd-wait", "2", "--restart",
               "--out-dir", str(path)]
    for step, cmd, messages in [(SETUP, "--server-cmd", "--stage1-"), (AFTER, "--restart-cmd", "--restart-")]:
        for line in step:
            command += [cmd, line]
            if " run say CF_" in line:
                command += [messages + "expect-log", line.split()[-1]]
        command += [messages + "expect-log", "Comforts 0.1.0 ready"]
        for marker in FORBID + ["QUARANTINE"]:
            command += [messages + "forbid-log", marker]
    if args.registry_build:
        command.append("--registry-build")
    subprocess.run(command, check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hosts", required=True)
    ap.add_argument("--mod", type=Path, default=BASE / "mod")
    ap.add_argument("--registry-build", action="store_true", help="Compile an unpacked release in strict registry mode")
    ap.add_argument("--out", type=Path, required=True)
    run(ap.parse_args())
