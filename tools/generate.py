#!/usr/bin/env python3
"""Build the static cloth, wooden rails and rope models, recipes and ID dispatch."""
import argparse
import ctypes
import ctypes.util
import json
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "mod"
ASSETS = "assets/comforts/"
DATA = "data/comforts/"
COLORS = ("white orange magenta light_blue yellow lime pink gray light_gray cyan "
          "purple blue brown green red black").split()
FACING = dict(north=0, east=90, south=180, west=270)
FACES = ("up", "down", "north", "south", "east", "west")
ROPE = "rope_and_nail"
outputs = {}


def emit(path, value):
    assert path not in outputs, path
    outputs[path] = value if isinstance(value, str) else json.dumps(value, indent=2) + "\n"


def model(name, textures, elements):
    emit(ASSETS + "models/block/" + name + ".json", {
        "ambientocclusion": "cloth" in textures,
        "textures": {"particle": next(iter(textures.values())), **textures},
        "elements": elements,
    })


def face(uv, name="cloth", rotation=0):
    # Fabric and wood share a 64 × 64 sheet. Model UVs use sixteenths.
    scale = 4 if name == "cloth" else 1
    return {"uv": [x / scale for x in uv], "texture": "#" + name,
            **({"rotation": rotation} if rotation else {})}


def box(a, b, faces, tilt=False):
    data = {"from": a, "to": b, "faces": faces}
    if tilt:
        data["rotation"] = {"axis": "x", "origin": [8, 7.25, 16], "angle": -22.5}
    return data


def fabric(color, hammock, head):
    # In the default orientation the pillow is north, the sleeper's feet south.
    family = "hammock" if hammock else "sleeping_bag"
    prefix = family + "_" + color
    name = prefix + ("_head" if head else "_foot")
    h, pad, row = (1, 1, 1 if head else 17) if hammock else (3, 0, 3 if head else 22)
    length = 15 if hammock else 16
    start = h
    end = start + 16 - 2 * pad
    bottom = end + h
    faces = {
        "up": face([start, row, end, row + length]),
        "down": face([bottom + 16 - 2 * pad, row + length, bottom, row]),
        "west": face([h, row, 0, row + length], rotation=90),
        "east": face([end, row, end + h, row + length], rotation=270),
    }
    if not hammock:
        if head:
            faces["north"] = face([19, 3, 3, 0])
        else:
            faces["south"] = face([35, 22, 19, 19])
    parts = [box([pad, 0, pad if head else 0],
                 [16 - pad, h, 16 if head else 16 - pad], faces)]
    if hammock:
        z = 0 if head else 15
        rail = {"up": face([31, 0, 47, 1]), "down": face([47, 0, 63, 1]),
                "west": face([30, 1, 31, 2]), "east": face([47, 1, 48, 2]),
                "north": face([31, 1, 47, 2]), "south": face([48, 1, 64, 2])}
        parts.append(box([0, 0, z], [16, 1, z + 1], rail))
    model(name, {"cloth": f"comforts:block/{family}/{color}"}, parts)


def rigging(tied):
    # North points away from the supporting wall at z=16. The loose coil
    # unrolls into two loops, a neck, a stop knot and a fork to the rail.
    parts = []

    def piece(a, b, dark=False, nail=False, tilt=False):
        uv = [1, 1, 2, 2] if nail else [6, 10, 7, 11] if dark else [6, 9, 7, 10]
        mat = "nail" if nail else "twine"
        parts.append(box(a, b, {side: face(uv, mat) for side in FACES}, tilt))

    piece([7, 6.5, 13], [9, 7.5, 16], nail=True)
    piece([7.5, 6, 13], [8.5, 8, 16], nail=True)
    if not tied:
        for i in range(5):
            y = 0.25 + i
            piece([6.5, y, 12.35], [9.5, y + 1, 15.35], dark=bool(i % 2))
        for x in (6.5, 8.5):
            piece([x, 5.25, 13.35], [x + 1, 7.25, 14.35])
    else:
        for x in (6.5, 8.5):
            piece([x, 6.75, 12], [x + 1, 7.75, 15], tilt=True)
        for i in range(3):
            piece([6.5, 5.75, 9 + i], [9.5, 8.75, 10 + i], dark=i == 1, tilt=True)
        piece([7.5, 6.75, 5.5], [8.5, 7.75, 9], dark=True, tilt=True)
        for i in range(2):
            piece([7, 6.25, 3.5 + i], [9, 8.25, 4.5 + i], dark=i == 0, tilt=True)
        # Rotate the fork towards the middle. At z=-1.45 the two loose ends
        # enter the rail, with no coplanar faces along the fabric seam.
        parts.append(box([0, 7.25, -1.45], [16, 7.25, 5.25],
                         {"up": face([0, 16, 16, 9], "twine"),
                          "down": face([0, 9, 16, 16], "twine")}, True))
    model(ROPE + ("_taut" if tied else "_loose"),
          {"twine": "comforts:block/rope_base", "nail": "comforts:block/nail"}, parts)


def variant(model_name, y):
    return {"model": "comforts:block/" + model_name, **({"y": y} if y else {})}


def register_item(name, title, lang):
    item = "comforts:" + name
    lang["block.comforts." + name] = title
    lang["item.comforts." + name] = title
    emit(ASSETS + f"items/{name}.json",
         {"model": {"type": "minecraft:model", "model": "comforts:item/" + name}})
    emit(ASSETS + f"models/item/{name}.json",
         {"parent": "minecraft:item/generated", "textures": {"layer0": "comforts:item/" + name}})
    variants = {}
    if name == ROPE:
        for d, y in {**FACING, "up": 0, "down": 180}.items():
            for linked, form in [("true", "taut"), ("false", "loose")]:
                variants[f"facing={d},connected={linked}"] = variant(ROPE + "_" + form, y)
    else:
        for d, y in FACING.items():
            for part in ("rolled", "foot", "head"):
                variants[f"facing={d},part={part}"] = variant(
                    name + ("_head" if part == "head" else "_foot"), y)
    emit(ASSETS + f"blockstates/{name}.json", {"variants": variants})
    # The foot owns the item. Breaking the other half recovers it from the foot.
    conditions = [{"condition": "minecraft:survives_explosion"}]
    if name != ROPE:
        conditions.append({"condition": "minecraft:inverted", "term": {
            "condition": "minecraft:block_state_property", "block": item,
            "properties": {"part": "head"}}})
    emit(DATA + f"loot_table/blocks/{name}.json", {
        "type": "minecraft:block", "pools": [{"rolls": 1, "conditions": conditions,
            "entries": [{"type": "minecraft:item", "name": item}]}]})


def shaped(name, group, pattern, key, count=1):
    emit(DATA + f"recipe/{name}.json", {
        "type": "minecraft:crafting_shaped", "category": "misc", "group": "comforts:" + group,
        "pattern": pattern, "key": {k: "minecraft:" + v for k, v in key.items()},
        "result": {"id": "comforts:" + name, "count": count},
    })


def teach(name, item, recipes):
    emit(DATA + "advancement/recipes/" + name + ".json", {
        "criteria": {"materials": {"trigger": "minecraft:inventory_changed",
                                   "conditions": {"items": [{"items": item}]}}},
        "rewards": {"recipes": ["comforts:" + recipe for recipe in recipes]},
    })


def generate():
    lang = {
        "itemGroup.comforts": "Comforts",
        "comforts.tip.portable": "Use to place and try to sleep.",
        "comforts.tip.permanent": "Sneak to leave it in place.",
        "comforts.tip.cloth": "Hang on a pair of facing ropes.",
        "comforts.tip.rope": "Leave four open blocks between supports.",
        "comforts.tip.spawn": "Keeps your respawn point.",
        "comforts.blocked": "There isn't enough room here.",
        "comforts.missing": "Place another rope opposite this one with two empty blocks between them.",
        "comforts.in_use": "Someone is already resting here.",
        "comforts.mount": "Dismount before resting.",
        "comforts.custom": "Only plain gear can be placed. Your item is unchanged.",
        "comforts.unsupported": "This world does not allow sleep here.",
        "comforts.day_only": "You can only use this during the day.",
        "comforts.night_only": "You can only sleep at night or during thunderstorms.",
        "comforts.day": "Daytime sleep is unavailable in this world.",
        "comforts.disabled": "Resting here is disabled.",
        "comforts.rested": "You are still well rested.",
        "comforts.unsafe": "You can't sleep near monsters.",
        "comforts.distance": "Move closer to rest.",
        "comforts.broken": "Your sleeping bag wore out.",
    }
    settings = {
        "autoUse": ("Sleep on placement", "Sneak while placing to keep the bag spread out after waking."),
        "sleepingBagUse": ("Sleeping bag hours", "Your world's sleep rules still apply."),
        "hammockUse": ("Hammock hours", "Daytime naps require world support. The Overworld normally allows sleep at night."),
        "sleepingBagBreakChance": ("Bag wear chance", "Percentage chance of losing a bag when you wake, including when you leave early."),
        "sleepingBagBreakChanceLuckMultiplier": ("Luck modifier", "Multiply your luck by this value and add the result to the wear chance."),
        "sleepingBagEffects": ("Wake effects", "Separate entries with commas. For Speed II for 20 seconds use minecraft:speed;20;2."),
        "sleepingBagsStopPhantoms": ("Bags deter phantoms", "Reset your time since rest when you use a sleeping bag."),
        "hammocksStopPhantoms": ("Hammocks deter phantoms", "Reset your time since rest when you use a hammock."),
        "restrictSleeping": ("Rest between sleeps", "After skipping a night, wait before using Comforts gear again."),
        "restMultiplier": ("Rest divisor", "Divide the skipped ticks by this number to set the wait. A higher value shortens it."),
        "enableSleepingBagRecipes": ("Sleeping bag recipes", "Enable crafting and dyeing bags. Restart the world after changing this setting."),
        "enableHammockRecipes": ("Hammock recipes", "Enable cloth, dyeing and rope recipes. Restart the world after changing this setting."),
    }
    for key, (label, hint) in settings.items():
        lang["config.comforts." + key] = label
        lang["config.comforts." + key + ".tooltip"] = hint
    register_item(ROPE, "Rope and Nail", lang)
    rigging(False)
    rigging(True)
    shaped(ROPE, ROPE, ["SS ", "SI ", "  S"], {"S": "string", "I": "iron_ingot"}, 2)
    teach(ROPE, "minecraft:string", [ROPE])
    for color in COLORS:
        teach("wool_" + color, "minecraft:" + color + "_wool",
              ["sleeping_bag_" + color, "hammock_" + color])
        teach("dye_" + color, "minecraft:" + color + "_dye",
              ["dye_sleeping_bag_" + color, "dye_hammock_" + color])
    entries = {ROPE: "Rope"}
    motion = []
    for family, title, kind in [("sleeping_bag", "Sleeping Bag", "Bag"), ("hammock", "Hammock Cloth", "Cloth")]:
        items = []
        for color in COLORS:
            name = family + "_" + color
            entries[name] = kind
            items.append("comforts:" + name)
            register_item(name, color.replace("_", " ").title() + " " + title, lang)
            fabric(color, family == "hammock", False)
            fabric(color, family == "hammock", True)
            wool = color + "_wool"
            if family == "hammock":
                shaped(name, family, [" T ", "SWS", " T "], {"S": "string", "T": "stick", "W": wool})
            else:
                shaped(name, family, ["W", "W", "W"], {"W": wool})
            # Vanilla transmutation copies the original item's component patch.
            emit(DATA + f"recipe/dye_{name}.json", {
                "type": "minecraft:crafting_transmute", "category": "misc", "group": f"comforts:dye_{family}",
                "input": f"#comforts:{family}s", "material": f"minecraft:{color}_dye",
                "result": {"id": "comforts:" + name, "count": 1}})
        for cat in ("block", "item"):
            emit(DATA + f"tags/{cat}/{family}s.json", {"replace": False, "values": items})
        motion += items
    emit("data/minecraft/tags/block/blocks_motion_no_leaves.json", {"replace": False, "values": motion})
    emit(ASSETS + "lang/en_us.json", lang)
    # Static dispatch avoids parsing identifiers or scanning the palette on unrelated events.
    xxh = ctypes.CDLL(ctypes.util.find_library("xxhash")).XXH64
    xxh.restype = ctypes.c_uint64
    xxh.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint64]
    lines = ["namespace comforts", "", "// Generated by tools/generate.py. XXH64 with the registry seed 0.",
             "@budget(max_heap_allocs: 0)", "priv fn gear(hash: u64) -> Gear {", "    match hash {"]
    for name, kind in entries.items():
        key = ("comforts:" + name).encode()
        lines.append(f"        0x{xxh(key, len(key), 0):016X}u64 => .{kind}, // {name}")
    lines += ["        _ => .Other,", "    }", "}", "", "priv fn color_name(index: u8) -> str {",
              "    match index {"]
    lines += [f'        {i}u8 => "{color}",' for i, color in enumerate(COLORS)]
    lines += ['        _ => "",', "    }", "}", ""]
    emit("src/palette.blood", "\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generate()
    for name, source in outputs.items():
        path = MOD / name
        if args.check:
            if not path.is_file() or path.read_bytes() != source.encode():
                raise SystemExit("Resource drift in " + name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source.encode())
    for directory in ["assets", "data"]:
        for path in (MOD / directory).rglob("*.json"):
            if path.relative_to(MOD).as_posix() not in outputs:
                raise SystemExit("Unexpected resource " + str(path))
    print(f"{len(outputs)} reproducible resources and dispatch files")


if __name__ == "__main__":
    main()
