"""Generate and run real integrated-server scenarios with marrow-fleet."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

BAG = "comforts:sleeping_bag_red"
CLOTH = "comforts:hammock_blue"
ROPE = "comforts:rope_and_nail"
BASE = Path(__file__).resolve().parents[1]
SPAWN = 'if data entity @p {respawn:{pos:[I;12,-60,12],forced:1b,dimension:"minecraft:overworld"}}'
LYING = "if data entity @p sleeping_pos"
AWAKE = "unless data entity @p sleeping_pos"
EMPTY = "if block 0 -60 -1 minecraft:air if block 0 -60 0 minecraft:air"
ERRORS = ("BLOCK_CHANGE_RING_FULL", "CMD_EXEC_FAIL", "TRAP_", "MOD_LOAD_FAILED", "MOD_QUARANTINED",
          "QUARANTINE MOD", "SVC_ERR_", "HOOK_REENTRY_SKIPPED", "Missing texture", "Unable to load model")
FORBID = [*ERRORS, "Unknown item", "Unknown block", "Failed to parse", "Couldn't parse", "Error loading"]


class Scene:
    def __init__(self, name):
        self.steps = []
        self.markers = []
        self.name = "comforts_" + name
        self.assertions = [dict(type="ring_counters", dropped_commands=0),
                           dict(type="logs_absent", patterns=FORBID)]

    def cmd(self, *commands):
        self.steps.extend(dict(type="cmd", text="/" + line) for line in commands)

    def check(self, label, condition):
        marker = "CF_" + label.upper()
        assert marker not in self.markers and marker.replace("_", "").isalnum(), marker
        self.cmd(f"execute {condition} run say {marker}")
        self.markers.append(marker)

    def count(self, label, item, n):
        if n == 0:
            self.check(label, 'unless data entity @p Inventory[{id:"' + item + '"}]')
            return
        self.cmd(f"execute store result score #count camp run clear @p {item} 0")
        self.check(label, f"if score #count camp matches {n}")

    def time(self, label, ticks):
        self.cmd("execute store result score #clock camp run time query day")
        self.check(label, f"if score #clock camp matches {ticks}")

    def wait(self, ticks):
        while ticks > 0:
            step = dict(type="wait", ticks=min(ticks, 40))
            # The expedition generates several distant regions on first entry.
            if self.name == "comforts_expedition":
                step["timeout_ms"] = 20000
            self.steps.append(step)
            ticks -= 40

    def shot(self, name):
        self.steps.append(dict(type="screenshot", save=name + ".png", non_blank=True))

    def act(self, kind, **fields):
        self.steps.append(dict(type="act", action=dict(type=kind, **fields)))

    def key(self, key, action="tap"):
        self.act("key", key=key, action=action, **({"hold_ticks": 2} if action == "tap" else {}))
        self.wait(4)

    def click(self, point, button="right", hold=2, after=10):
        self.act("look", at=point)
        self.wait(5)
        self.act("click", action="tap", button=button, x=640, y=360, hold_ticks=hold)
        self.wait(after)

    def place(self, target, face="up", slot=0):
        self.act("place", pos=target, face=face, hotbar_slot=slot)
        self.wait(10)

    def start(self, time=15000):
        self.cmd("scoreboard objectives add camp dummy", "gamerule advance_time true",
                 f"time set {time}", "spawnpoint @p 12 -60 12",
                 "tp @p 0.5 -60 -2.5 0 38", f"item replace entity @p hotbar.0 with {BAG} 2",
                 "gamemode survival @p")
        self.wait(15)

    def write(self, root, software=False):
        allow = ["Failed to fetch user properties", "Failed to fetch Realms feature flags",
                 "MinecraftClientHttpException"]
        if software:
            allow.append("Failed to create backend Vulkan")
        data = dict(id=self.name, mc_versions=["26.4.1"], timeout_ms=240000,
                    strict_input=True, strict_logs=True, allow_log_patterns=allow,
                    world=dict(name=self.name, preset="superflat", mode="creative", cheats=True,
                               time="noon", weather="clear", difficulty="peaceful"),
                    steps=self.steps, assertions=self.assertions)
        root.mkdir(exist_ok=True, parents=True)
        out = root / (self.name + ".json.txt")
        out.write_text(json.dumps(data, indent=2) + "\n")
        return out


def halves(portable=True):
    props = f'portable={str(portable).lower()},facing=south'
    return f"if block 0 -60 -1 {BAG}[part=foot,{props}] if block 0 -60 0 {BAG}[part=head,{props}]"


def travel(s):
    s.start()
    s.place([0, -61, -1])
    s.check("original_spawn_during", SPAWN)
    s.check("both_halves", halves())
    s.check("actually_sleeping", LYING)
    s.count("one_held", BAG, 1)
    s.shot("asleep")
    s.wait(115)
    s.check("original_spawn_after", SPAWN)
    s.time("morning", "0..500")
    s.check("repacked", AWAKE + " " + EMPTY)
    s.count("one_returned", BAG, 2)
    s.wait(10)
    s.shot("awake")


def forced(s):
    s.start()
    s.cmd("gamerule players_sleeping_percentage 101")
    s.place([0, -61, -1])
    s.check("sleep_before_destroy", LYING)
    s.cmd("setblock 0 -60 -1 air destroy")
    s.wait(20)
    s.check("wake_after_destroy", AWAKE)
    s.check("both_gone", EMPTY)
    s.cmd("tp @p 0.5 -60 -0.5")
    s.wait(25)
    s.count("no_duplicate", BAG, 2)
    s.time("still_night", "15000..16000")
    s.check("destroy_spawn", SPAWN)
    s.shot("destroyed")


def injury(s):
    s.start()
    s.place([0, -61, -1])
    s.check("sleep_before_damage", LYING)
    s.cmd("damage @p 2 minecraft:generic")
    s.wait(25)
    s.check("wake_after_damage", AWAKE)
    s.check("hurt_gear", EMPTY)
    s.count("hurt_inventory", BAG, 2)
    s.time("short_night", "15000..16000")
    s.check("damage_spawn", SPAWN)
    s.shot("damaged")


def posts(s, test_invalid=False):
    s.start(2000)
    s.cmd("fill -2 -60 4 -2 -56 4 oak_log", "fill 3 -60 4 3 -56 4 stone",
          f"item replace entity @p hotbar.0 with {ROPE} 2",
          f"item replace entity @p hotbar.1 with {CLOTH} 2")
    if test_invalid:
        s.place([0, -61, -1])
        s.check("no_floor_rope", EMPTY)
        s.count("floor_keeps_rope", ROPE, 2)
        s.place([0, -61, -1], slot=1)
        s.check("no_floor_cloth", EMPTY)
        s.count("floor_keeps_cloth", CLOTH, 2)
    s.cmd("tp @p 0.5 -60 4.5 90 3.43")
    s.wait(10)
    s.place([-2, -59, 4], "east")
    s.check("near_rope", f"if block -1 -59 4 {ROPE}[facing=east,connected=false]")
    s.shot("coil")
    if test_invalid:
        s.place([-1, -59, 4], "east", 1)
        s.count("one_anchor_keeps_cloth", CLOTH, 2)
    s.cmd("tp @p 0.5 -60 4.5 -90 6.30")
    s.wait(10)
    s.place([3, -59, 4], "west")
    s.check("far_rope", f"if block 2 -59 4 {ROPE}[facing=west,connected=false]")
    if test_invalid:
        s.cmd("setblock 0 -59 4 minecraft:glass", "tp @p 1.5 -60 4.5 -90 8")
        s.wait(6)
        s.place([2, -59, 4], "west", 1)
        s.check("glass_intact", "if block 0 -59 4 minecraft:glass if block 1 -59 4 air")
        s.count("blocked_keeps_cloth", CLOTH, 2)
        s.cmd("setblock 0 -59 4 air", "tp @p 0.5 -60 4.5 -90 6.30")
        s.wait(8)
    s.place([2, -59, 4], "west", 1)
    s.count("debit_cloth", CLOTH, 1)
    s.count("debit_ropes", ROPE, 0)
    s.check("hung", f"if block 1 -59 4 {CLOTH}[facing=west,part=foot] "
            f"if block 0 -59 4 {CLOTH}[facing=west,part=head] "
            f"if block -1 -59 4 {ROPE}[connected=true] if block 2 -59 4 {ROPE}[connected=true]")
    s.cmd("tp @p 1.5 -60 1.5 0 10.45")
    s.key("3")
    s.shot("suspended")


def rigging(s):
    posts(s, test_invalid=True)
    s.click([1.5, -58.94, 4.5])
    s.check("day_denied", AWAKE)
    s.time("no_day_skip", "2000..3000")
    s.shot("daytime")
    s.cmd("time set 15000")
    s.wait(10)
    s.click([1.5, -58.94, 4.5])
    s.check("hammock_sleep", LYING)
    s.check("hammock_spawn", SPAWN)
    s.wait(120)
    s.time("hammock_morning", "0..500")
    s.check("hammock_stays", AWAKE + f" if block 1 -59 4 {CLOTH} if block 0 -59 4 {CLOTH}")
    s.cmd("tp @p 1.5 -60 1.5 0 10.45", "setblock -2 -59 4 air")
    s.wait(30)
    s.check("detached", "if block -1 -59 4 air if block 0 -59 4 air if block 1 -59 4 air "
            f"if block 2 -59 4 {ROPE}[connected=false]")
    s.shot("detached")
    s.cmd("tp @p 0.5 -60 4.5 0 0")
    s.wait(30)
    s.count("cloth_back", CLOTH, 2)
    s.count("rope_back", ROPE, 1)
    s.check("no_extra_drops", "unless entity @e[type=item]")


def hazards(s):
    s.start(2000)
    s.place([0, -61, -1])
    s.check("bag_day_denied", AWAKE + " " + halves())
    s.count("still_placed", BAG, 1)
    s.key("2")
    s.cmd("time set 15000", "setblock 0 -59 0 stone")
    s.wait(6)
    s.click([0.5, -59.82, -0.5])
    s.check("obstructed", AWAKE + " " + halves())
    s.shot("obstruction")
    s.cmd("setblock 0 -59 0 air", "difficulty normal",
          "summon zombie 3.5 -60 0.5 {NoAI:1b,Silent:1b,PersistenceRequired:1b}")
    s.wait(8)
    s.click([0.5, -59.82, -0.5])
    s.check("hostile", AWAKE + " if entity @e[type=zombie] " + halves())
    s.shot("monster")
    s.cmd("difficulty peaceful")
    s.wait(20)
    s.click([0.5, -59.82, -0.5])
    s.wait(12)
    s.shot("safe_sleep")
    s.check("safe_again", LYING)
    s.wait(8)
    s.key("escape")
    s.wait(20)
    s.check("voluntary_exit", AWAKE + " " + EMPTY)
    s.check("hazards_spawn", SPAWN)
    s.count("safe_return", BAG, 2)
    s.time("no_early_skip", "15000..16000")
    s.shot("left_early")


def steady(s):
    s.start()
    s.key("left_shift", "down")
    s.place([0, -61, -1])
    s.key("left_shift", "up")
    s.check("sneak", AWAKE + " " + halves(False))
    s.key("2")
    s.click([0.5, -59.82, -0.5])
    s.check("manual_rest", LYING)
    s.wait(120)
    s.check("persistent", AWAKE + " " + halves(False))
    s.cmd("tp @p 0.5 -60 2.5 180 36")
    s.wait(10)
    s.click([0.5, -59.82, 0.5], "left", hold=14)
    s.check("removed_head", EMPTY)
    s.cmd("tp @p 0.5 -60 0.5")
    s.wait(25)
    s.count("head_drops_once", BAG, 2)
    s.check("no_orphan", "unless entity @e[type=item]")
    s.shot("mined")


def options(s):
    s.start()
    s.cmd("scoreboard objectives add phantom minecraft.custom:minecraft.time_since_rest")
    s.wait(45)
    s.cmd("execute store result score #before camp run scoreboard players get @p phantom")
    s.check("stat_present", "if score #before camp matches 30..")
    s.place([0, -61, -1])
    s.check("effects_sleep", LYING)
    s.wait(125)
    s.check("wear", AWAKE + " " + EMPTY)
    s.count("worn_out", BAG, 1)
    s.check("speed_ii", 'if data entity @p active_effects[{id:"minecraft:speed",amplifier:1b}]')
    s.check("jump_i", 'if data entity @p active_effects[{id:"minecraft:jump_boost"}]')
    s.check("phantoms", "if score @p phantom >= #before camp")
    s.cmd("tp @p 0.5 -60 -2.5 0 38", "time set 15000")
    s.wait(8)
    s.place([0, -61, -1])
    s.check("rested", AWAKE + " " + halves())
    s.count("last_placed", BAG, 0)
    s.shot("recovery")


def manual(s):
    s.start()
    s.place([0, -61, -1])
    s.check("no_auto", AWAKE + " " + halves(False))
    s.key("2")
    s.click([0.5, -59.82, -0.5], after=22)
    s.check("use_disabled", AWAKE + " " + halves(False))
    s.check("manual_spawn", SPAWN)
    s.count("no_repack", BAG, 1)
    s.shot("disabled")


def craft(s, label, ingredients, target, count=1, enabled=True, extra=""):
    s.cmd("setblock 0 -60 -1 barrel", "setblock 0 -60 0 crafter[orientation=north_up]")
    for slot, item in ingredients.items():
        s.cmd(f"item replace block 0 -60 0 container.{slot} with {item}")
    s.cmd("setblock 1 -60 0 redstone_block")
    s.wait(20)
    if enabled:
        s.check(label, f"if items block 0 -60 -1 container.0 {target}[count={count}{extra}] "
                "unless items block 0 -60 0 container.* *")
    else:
        slot, item = next(iter(ingredients.items()))
        s.check(label, f"unless items block 0 -60 -1 container.* * if items block 0 -60 0 container.{slot} {item}")
    s.cmd("setblock 1 -60 0 air", "setblock 0 -60 0 air", "setblock 0 -60 -1 air")


def workshop(s, enabled):
    s.start(2000)
    s.cmd("give @p blue_wool", "give @p string", "give @p red_dye")
    s.wait(8)
    s.check("book", 'if entity @p[advancements={comforts:recipes/wool_blue=true,'
            'comforts:recipes/rope_and_nail=true,comforts:recipes/dye_red=true}]')
    wool = {i: "red_wool" for i in [1, 4, 7]}
    cloth = {1: "stick", 3: "string", 4: "blue_wool", 5: "string", 7: "stick"}
    cord = {0: "string", 1: "string", 3: "string", 4: "iron_ingot", 8: "string"}
    craft(s, "vertical_wool", wool, BAG, enabled=enabled)
    craft(s, "sticks_and_string", cloth, CLOTH, enabled=enabled)
    craft(s, "two_ropes", cord, ROPE, 2, enabled)
    craft(s, "redye_bag", {0: "comforts:sleeping_bag_white", 8: "red_dye"}, BAG, enabled=enabled)
    craft(s, "redye_cloth", {2: "blue_dye", 6: "comforts:hammock_red"}, CLOTH, enabled=enabled)
    craft(s, "mixed_wool", {**wool, 1: "blue_wool"}, BAG, enabled=False)
    s.shot("recipe-checks")


def recipes(s):
    workshop(s, True)


def filtered(s):
    workshop(s, False)


def protection(s):
    s.start(3000)
    s.cmd("setblock 0 -60 0 barrel", "item replace block 0 -60 0 container.0 with diamond 3")
    s.place([0, -61, -1])
    s.check("no_overwrite", "if block 0 -60 -1 air if items block 0 -60 0 container.0 diamond[count=3]")
    s.count("no_debit", BAG, 2)
    s.cmd("setblock 0 -60 0 air", f'item replace entity @p hotbar.0 with {BAG}[custom_name="Trail"] 2')
    s.wait(7)
    s.place([0, -61, -1])
    s.check("named_refused", EMPTY)
    s.check("name_saved", f'if items entity @p hotbar.0 {BAG}[custom_name="Trail",count=2]')
    s.shot("named")
    s.cmd(f"item replace entity @p hotbar.0 with {BAG}[custom_data={{serial:37}}] 2")
    s.wait(6)
    s.place([0, -61, -1])
    s.check("data_refused", EMPTY)
    s.check("serial_saved", f"if items entity @p hotbar.0 {BAG}[custom_data={{serial:37}},count=2]")
    s.cmd(f"item replace entity @p hotbar.0 with {BAG} 2")
    s.wait(8)
    s.place([0, -61, -1])
    s.check("still_placeable", halves())
    s.cmd("setblock 0 -60 0 barrel", "item replace block 0 -60 0 container.0 with emerald 5")
    s.wait(12)
    s.check("safe_replacement", "if block 0 -60 -1 air if items block 0 -60 0 container.0 emerald[count=5]")
    s.cmd("tp @p 0.5 -60 -0.5")
    s.wait(25)
    s.count("replacement_refund", BAG, 2)
    s.shot("barrel")


def travel_real(s):
    s.start()
    s.cmd("gamerule immediate_respawn true",
          "execute in minecraft:the_nether run forceload add -4 -4 4 4")
    s.wait(30)
    s.cmd("execute in minecraft:the_nether run fill -4 115 -4 4 119 4 stone",
          "execute in minecraft:the_nether run fill -3 116 -3 3 118 3 air",
          "execute as @a in minecraft:the_nether run tp @s 0.5 116 -2.5 0 38")
    s.wait(40)
    s.place([0, 115, -1])
    s.check("unsafe_dimension", "as @a at @s if dimension minecraft:the_nether "
            f"unless data entity @s sleeping_pos if block 0 116 -1 {BAG} if block 0 116 0 {BAG}")
    s.check("nether_spawn", "as @a at @s " + SPAWN.replace("@p", "@s"))
    s.shot("nether")
    s.cmd("execute as @a in minecraft:overworld run tp @s 0.5 -60 -2.5 0 38", "time set 15000")
    s.wait(40)
    s.place([0, -61, -1])
    s.check("camp_after_travel", LYING)
    s.wait(120)
    s.check("back_at_camp", EMPTY + " " + SPAWN)
    s.count("after_travel", BAG, 1)
    s.cmd("kill @p")
    s.wait(60)
    s.check("home", "positioned 12.5 -60 12.5 if entity @p[distance=..2] " + SPAWN)
    s.shot("returned_home")


def no_spawn(s):
    s.cmd("scoreboard objectives add camp dummy", "gamerule advance_time true", "time set 15000", "tp @p 0.5 -60 -2.5 0 38",
          f"item replace entity @p hotbar.0 with {BAG}", "gamemode survival @p")
    s.wait(12)
    s.check("not_set_before", "unless data entity @p respawn")
    s.time("no_spawn_night", "15000..15500")
    s.place([0, -61, -1])
    s.check("not_set_during", LYING + " unless data entity @p respawn")
    s.wait(125)
    s.check("not_set_after", EMPTY + " " + AWAKE + " unless data entity @p respawn")
    s.time("no_spawn_dawn", "0..550")
    s.count("lone_bag_returned", BAG, 1)
    s.check("none_spilled", "unless entity @e[type=item]")
    s.shot("no_spawn")


def overflow(s):
    s.start()
    s.cmd(f"item replace entity @p hotbar.0 with {BAG}", "give @p cobblestone 2240")
    s.wait(15)
    s.place([0, -61, -1])
    s.check("last_bag", LYING)
    s.cmd("item replace entity @p hotbar.0 with cobblestone 64")
    s.wait(125)
    s.check("overflow_placed", AWAKE + " " + EMPTY)
    s.count("all_original_items", "cobblestone", 2304)
    s.check("overflow_drop", f"if items entity @e[type=item,limit=1] contents {BAG}[count=1]")
    s.shot("overflow")
    s.cmd("tp @p 5.5 -60 5.5", "item replace entity @p hotbar.0 with air",
          "tp @p @e[type=item,limit=1]")
    s.wait(35)
    s.count("picked_up", BAG, 1)
    s.check("no_duplicates", "unless entity @e[type=item]")


def sit(s):
    s.start(2000)
    s.place([0, -61, -1])
    s.key("2")
    s.cmd("setblock 0 -60 -3 oak_slab[type=bottom]", "tp @p 0.5 -60 -5.5 0 20.47")
    s.wait(12)
    s.click([0.5, -59.50, -2.5], after=18)
    s.check("mounted", "as @p on vehicle if entity @s[type=marrow_sit:anchor]")
    s.cmd("time set 15000")
    s.click([0.5, -59.82, -0.5])
    s.check("seat_preserved", "unless data entity @p sleeping_pos as @p on vehicle if entity @s[type=marrow_sit:anchor]")
    s.shot("mounted")
    s.key("left_shift")
    s.wait(15)
    s.cmd("tp @p 0.5 -60 -1.7 0 39")
    s.wait(10)
    s.click([0.5, -59.82, -0.5], after=20)
    s.check("rest_after_seat", LYING + " unless entity @e[type=marrow_sit:anchor]")
    s.wait(115)
    s.check("seat_cleanup", AWAKE + " " + SPAWN + " " + EMPTY + " unless entity @e[type=marrow_sit:anchor]")
    s.count("seat_refund", BAG, 2)
    s.shot("off_seat")


def water(s):
    s.start(2000)
    # A two-block pool surrounded by solid blocks. Aim through water at the floor.
    s.cmd("fill -2 -60 -3 2 -60 2 stone", "fill 0 -60 -1 0 -60 0 water",
          "tp @p 0.5 -59 -1.5 0 68")
    s.wait(18)
    s.place([0, -61, -1])
    s.wait(10)
    s.check("wet", f"if block 0 -60 -1 {BAG}[part=foot,waterlogged=true] "
            f"if block 0 -60 0 {BAG}[part=head,waterlogged=true]")
    s.count("wet_cost", BAG, 1)
    s.shot("underwater")
    s.key("2")
    s.cmd("time set 15000")
    s.wait(7)
    s.click([0.5, -59.82, -0.5])
    s.check("wet_sleeping", LYING)
    s.wait(120)
    s.check("both_sources", AWAKE + " if block 0 -60 -1 water[level=0] if block 0 -60 0 water[level=0]")
    s.count("wet_refund", BAG, 2)
    s.check("wet_spawn", SPAWN)
    s.shot("pool")


def sweep(s):
    s.start(2000)
    s.place([0, -61, -1])
    s.check("pair", halves())
    s.cmd("fill 0 -60 -1 0 -60 0 air destroy")
    s.wait(20)
    s.check("sweep", EMPTY)
    s.cmd("tp @p 0.5 -60 -0.5")
    s.wait(25)
    s.count("sweep_return", BAG, 2)
    s.check("empty_after", "unless entity @e[type=item]")
    s.cmd("tp @p 0.5 -60 -2.5 0 38", "gamerule block_drops false")
    s.wait(8)
    s.place([0, -61, -1])
    s.check("new_pair", halves())
    s.cmd("setblock 0 -60 0 air destroy")
    s.wait(20)
    s.check("no_manual_drop", EMPTY + " unless entity @e[type=item]")
    s.count("no_drop_count", BAG, 1)
    s.cmd("gamerule block_drops true", "gamemode creative @p")
    s.wait(10)
    s.place([0, -61, -1])
    s.check("creative", halves())
    s.key("2")
    s.click([0.5, -59.82, -0.5], "left", hold=2)
    s.check("creative_remove", EMPTY + " unless entity @e[type=item]")
    s.count("creative_count", BAG, 1)
    s.shot("clean")


def death(s):
    s.start()
    s.cmd("gamerule immediate_respawn true", "gamerule players_sleeping_percentage 101")
    s.place([0, -61, -1])
    s.check("before_death", LYING + " " + halves())
    s.cmd("kill @p")
    s.wait(60)
    s.check("after_death", "positioned 12.5 -60 12.5 if entity @p[distance=..2] " + SPAWN + " " + AWAKE)
    # Account for either ordinary death drops or gear left in the world.
    s.cmd(f"execute if block 0 -60 -1 {BAG} run setblock 0 -60 -1 air destroy")
    s.wait(16)
    s.cmd("tp @p 0.5 -60 0.0")
    s.wait(40)
    s.cmd("execute at @e[type=item] run tp @p ~ ~ ~")
    s.wait(22)
    s.count("all_recovered", BAG, 2)
    s.check("clean_death", EMPTY + " unless entity @e[type=item]")
    s.cmd("tp @p 0.5 -60 -2.5 0 38")
    s.wait(9)
    s.place([0, -61, -1])
    s.check("after_rebirth", LYING + " " + halves())
    s.cmd("damage @p 1 minecraft:generic")
    s.wait(20)
    s.check("awake_again", AWAKE + " " + EMPTY)
    s.count("after_rebirth_count", BAG, 2)
    s.shot("resumed")


def home_bed(s):
    # Set home through regular gameplay. A bed spawn has no forced flag.
    home = 'if data entity @p {respawn:{pos:[I;12,-60,12],dimension:"minecraft:overworld"}} '
    home += 'unless data entity @p {respawn:{forced:1b}}'
    s.cmd("time set 2000", "gamerule advance_time true", "gamerule immediate_respawn true",
          "scoreboard objectives add camp dummy", "gamemode survival @p", "tp @p 12.5 -60 9.5 0 38",
          "item replace entity @p hotbar.0 with red_bed")
    s.wait(18)
    s.place([12, -61, 11])
    s.check("house", "if block 12 -60 12 red_bed[part=head] if block 12 -60 11 red_bed[part=foot]")
    s.click([12.5, -59.45, 11.5])
    s.check("real_spawn", home)
    s.shot("house")
    s.cmd("tp @p 0.5 -60 -2.5 0 38", f"item replace entity @p hotbar.0 with {BAG} 2", "time set 15000")
    s.wait(18)
    s.place([0, -61, -1])
    s.check("away", LYING + " " + home)
    s.wait(120)
    s.time("sunrise", "0..550")
    s.check("still_home", home + " " + AWAKE + " " + EMPTY)
    s.count("returned", BAG, 2)
    s.cmd("kill @p")
    s.wait(55)
    s.check("respawn_at_bed", "positioned 12.5 -60 12.5 if entity @p[distance=..2.7] " + home)
    s.shot("bedside")


def crosswise(s):
    s.start(2000)
    s.cmd("fill 0 -60 -2 0 -56 -2 oak_log", "fill 0 -60 3 0 -56 3 stone",
          "tp @p 0.5 -60 0.5 180 6",
          f'item replace entity @p hotbar.0 with {ROPE}[custom_name="Cliff"] 2')
    s.wait(10)
    s.place([0, -59, -2], "south")
    s.check("named_rope", f'if block 0 -59 -1 air if items entity @p hotbar.0 {ROPE}[custom_name="Cliff",count=2]')
    s.cmd(f"item replace entity @p hotbar.0 with {ROPE} 2")
    s.wait(6)
    s.place([0, -59, -2], "south")
    s.cmd("tp @p 0.5 -60 0.5 0 6")
    s.wait(10)
    s.place([0, -59, 3], "north")
    s.check("north_south", f"if block 0 -59 -1 {ROPE}[facing=south,connected=false] "
            f"if block 0 -59 2 {ROPE}[facing=north,connected=false]")
    s.cmd("tp @p 0.5 -60 0.5 180 8", f'item replace entity @p weapon.offhand with {CLOTH}[custom_name="River"] 2')
    s.wait(12)
    s.click([0.5, -58.77, -0.84])
    s.check("named_cloth", f'if block 0 -59 0 air if items entity @p weapon.offhand {CLOTH}[custom_name="River",count=2]')
    s.shot("custom")
    s.cmd(f"item replace entity @p weapon.offhand with {CLOTH} 2")
    s.wait(8)
    s.click([0.5, -58.77, -0.84])
    s.check("offhand", f"if items entity @p weapon.offhand {CLOTH}[count=1] "
            f"if block 0 -59 0 {CLOTH}[facing=south,part=foot] if block 0 -59 1 {CLOTH}[facing=south,part=head] "
            f"if block 0 -59 -1 {ROPE}[connected=true] if block 0 -59 2 {ROPE}[connected=true]")
    s.cmd("tp @p 2.5 -60 0.5 90 14")
    s.wait(15)
    s.shot("north_south")
    s.click([0.5, -58.94, 0.5], "left", hold=16)
    s.check("freed", "if block 0 -59 0 air if block 0 -59 1 air "
            f"if block 0 -59 -1 {ROPE}[connected=false] if block 0 -59 2 {ROPE}[connected=false]")
    s.cmd("tp @p 0.5 -60 0.5")
    s.wait(28)
    s.count("returned", CLOTH, 2)
    s.check("first_recovered", "unless entity @e[type=item]")


def colors(s):
    s.start(2000)
    s.cmd("gamerule block_drops false", "fill -2 -60 4 -2 -57 4 oak_log", "fill 3 -60 4 3 -57 4 spruce_log",
          f"setblock -1 -59 4 {ROPE}[facing=east]", f"setblock 2 -59 4 {ROPE}[facing=west]")
    palette = ("white orange magenta light_blue yellow lime pink gray light_gray cyan "
               "purple blue brown green red black").split()
    for color in palette:
        item = "comforts:sleeping_bag_" + color
        s.cmd(f"item replace entity @p hotbar.0 with {item}")
        s.wait(5)
        s.place([0, -61, -1])
        s.check("bag_" + color, f"if block 0 -60 0 {item}[part=head,facing=south] "
                f"if block 0 -60 -1 {item}[part=foot,facing=south] unless items entity @p hotbar.0 *")
        s.cmd("setblock 0 -60 -1 air")
        s.wait(5)
    s.cmd("tp @p 0.5 -60 4.5 -90 6.3")
    s.wait(10)
    for color in palette:
        item = "comforts:hammock_" + color
        s.cmd(f"item replace entity @p hotbar.0 with {item}")
        s.wait(5)
        s.place([2, -59, 4], "west")
        s.check("cloth_" + color, f"if block 0 -59 4 {item}[part=head,facing=west] "
                f"if block 1 -59 4 {item}[part=foot,facing=west] unless items entity @p hotbar.0 *")
        s.cmd("setblock 0 -59 4 air")
        s.wait(6)
    s.check("swept", "if block 0 -59 4 air if block 1 -59 4 air "
            f"if block -1 -59 4 {ROPE}[connected=false] if block 2 -59 4 {ROPE}[connected=false] "
            + EMPTY + " " + AWAKE + " " + SPAWN + " unless entity @e[type=item]")
    s.shot("finished")


def dye_data(s):
    s.start(2000)
    craft(s, "name_kept", {0: 'comforts:sleeping_bag_pink[custom_name="Peak"]', 8: "red_dye"},
          BAG, extra=',custom_name="Peak"')
    craft(s, "data_kept", {8: "blue_dye", 1: 'comforts:hammock_red[custom_data={number:81},custom_name="Cloth"]'},
          CLOTH, extra=',custom_data={number:81},custom_name="Cloth"')
    s.shot("dyed")


def help_text(s):
    s.start(2000)
    s.cmd(f"item replace entity @p hotbar.1 with {CLOTH} 4",
          f"item replace entity @p hotbar.2 with {ROPE} 2")
    s.wait(15)
    s.key("e")
    s.wait(15)
    for i, name in enumerate(["bag", "cloth", "fastener"]):
        s.act("mouse_move", x=496+36*i, y=494, space="fb")
        s.wait(7)
        s.shot(name)
        s.key("left_shift", "down")
        s.shot("more_" + name)
        s.key("left_shift", "up")
    s.key("escape")
    s.count("both_bags", BAG, 2)
    s.count("four_cloths", CLOTH, 4)
    s.count("two_pins", ROPE, 2)


def evicted(s):
    s.start()
    s.cmd("gamerule players_sleeping_percentage 101", "difficulty normal")
    s.place([0, -61, -1])
    s.check("at_pillow", LYING + " " + halves())
    # Replace the pillow with a solid block while the sleeper occupies it.
    s.cmd("setblock 0 -60 0 stone")
    s.wait(12)
    s.check("clear_position", "as @p at @s unless block ~ ~ ~ stone unless block ~ ~1 ~ stone")
    s.check("solid_untouched", AWAKE + " if block 0 -60 0 stone if block 0 -60 -1 air")
    s.check("undamaged", 'if data entity @p {Health:20.0f}')
    s.shot("replaced")
    s.cmd("tp @p 0.5 -60 -0.5")
    s.wait(28)
    s.count("whole_after_replace", BAG, 2)
    s.check("one_only", SPAWN + " unless entity @e[type=item]")
    s.time("still_dark", "15000..16000")


def recall(s):
    s.start()
    s.cmd("gamerule players_sleeping_percentage 101")
    s.place([0, -61, -1])
    s.check("before_recall", LYING)
    s.cmd("tp @p 7.5 -60 7.5 135 15")
    s.wait(24)
    s.check("position_kept", "positioned 7.5 -60 7.5 if entity @p[distance=..0.75] " + SPAWN)
    s.check("recall_exit", AWAKE + " " + EMPTY)
    s.count("no_abandoned_copy", BAG, 2)
    s.check("nothing_spilled", "unless entity @e[type=item]")
    s.time("no_skip", "15000..16000")
    s.shot("recalled")


def changeover(s):
    # Start within three blocks of the foot yet outside the pillow's reach.
    s.start(2000)
    s.place([0, -61, -1])
    s.cmd("tp @p 0.5 -60 -3.25 0 28", "time set 15000", "gamerule players_sleeping_percentage 101")
    s.key("2")
    s.wait(8)
    s.click([0.5, -59.82, -0.5])
    s.check("using_foot", LYING + " " + halves())
    s.shot("near_end")
    # A daylight transition initiated elsewhere must end a custom sleep.
    s.cmd("time set 2000")
    s.wait(24)
    s.check("rule_change", AWAKE + " " + EMPTY + " " + SPAWN)
    s.count("return_on_rule", BAG, 2)
    s.time("daytime_kept", "2000..2500")
    s.check("safe_after_rule", "unless entity @e[type=item]")
    s.shot("day_begins")


def early_exit(s):
    s.start()
    s.place([0, -61, -1])
    s.wait(8)
    s.check("early", LYING + " " + halves())
    # The keyboard and server command queues run independently.
    s.wait(10)
    s.key("escape")
    s.wait(24)
    s.check("left_bed", AWAKE + " " + EMPTY + " " + SPAWN)
    s.check("effect_on_exit", 'if data entity @p active_effects[{id:"minecraft:speed",amplifier:1b}]')
    s.count("broke_once", BAG, 1)
    s.time("still_night", "15000..15800")
    s.cmd("tp @p 0.5 -60 -2.5 0 38")
    s.wait(10)
    s.place([0, -61, -1])
    s.check("no_wait_on_exit", LYING + " " + halves())
    s.shot("second_nap")
    s.wait(120)
    s.count("both_worn", BAG, 0)
    s.time("finished_sleep", "0..500")
    s.check("nothing_left", AWAKE + " " + EMPTY + " unless entity @e[type=item] " + SPAWN)


def creative(s):
    # A Creative player keeps the held stack. Waking must not give them a second copy.
    s.start()
    s.cmd("gamemode creative @p")
    s.wait(10)
    s.place([0, -61, -1])
    s.check("creative_sleep", LYING + " " + halves())
    s.count("creative_original", BAG, 2)
    s.wait(120)
    s.time("creative_morning", "0..500")
    s.check("creative_clear", AWAKE + " " + EMPTY + " " + SPAWN + " unless entity @e[type=item]")
    s.count("creative_still", BAG, 2)
    s.cmd("gamemode survival @p", "tp @p 0.5 -60 -2.5 0 38",
          f"item replace entity @p weapon.offhand with {BAG} 2", "time set 15000")
    s.key("2")
    s.wait(10)
    s.click([0.5, -60, -0.5], after=14)
    s.check("offhand_rest", LYING + " " + halves() + f" if items entity @p weapon.offhand {BAG}[count=1]")
    s.count("offhand_debit", BAG, 3)
    s.shot("offhand")
    s.wait(120)
    s.count("offhand_equal", BAG, 4)
    s.check("offhand_clear", AWAKE + " " + EMPTY + " " + SPAWN + " unless entity @e[type=item]")
    s.time("second_dawn", "0..500")


def crossing(s):
    # While a camper sleeps, a server teleport crosses dimensions. No claim
    # or item can leak into a new rest with the same player or coordinates.
    s.start()
    s.cmd("gamerule players_sleeping_percentage 101", "forceload add -1 -1 1 1",
          "execute in minecraft:the_nether run forceload add -4 -4 4 4")
    s.wait(30)
    s.cmd("execute in minecraft:the_nether run fill -4 115 -4 4 119 4 stone",
          "execute in minecraft:the_nether run fill -3 116 -3 3 118 3 air")
    s.place([0, -61, -1])
    s.check("was_asleep", LYING + " " + halves())
    s.cmd("execute as @a in minecraft:the_nether run tp @s 0.5 116 -2.5 0 38")
    s.wait(50)
    s.check("awake_elsewhere", "as @a at @s if dimension minecraft:the_nether "
            "unless data entity @s sleeping_pos " + SPAWN.replace("@p", "@s"))
    s.shot("nether")
    s.cmd("execute as @a in minecraft:overworld run tp @s 0.5 -60 -2.5 0 38")
    s.wait(45)
    s.cmd(f"execute if block 0 -60 -1 {BAG} run setblock 0 -60 -1 air destroy")
    s.wait(10)
    s.cmd("tp @p 0.5 -60 -0.5")
    s.wait(27)
    s.count("reconciled", BAG, 2)
    s.check("after_crossing", AWAKE + " " + EMPTY + " " + SPAWN + " unless entity @e[type=item]")
    s.time("crossed_at_night", "15000..16000")
    s.cmd("tp @p 0.5 -60 -2.5 0 38", "gamerule players_sleeping_percentage 100")
    s.wait(10)
    s.place([0, -61, -1])
    s.check("can_sleep_again", LYING + " " + halves())
    s.wait(120)
    s.time("crossed_morning", "0..550")
    s.check("no_claim", AWAKE + " " + EMPTY + " " + SPAWN + " unless entity @e[type=item]")
    s.count("exact_count", BAG, 2)
    s.shot("back")


def restricted(s):
    posts(s)
    s.cmd("time set 15000")
    s.wait(10)
    s.click([1.5, -58.94, 4.5], after=22)
    s.check("hammock_disabled", AWAKE + " " + SPAWN + f" if block 1 -59 4 {CLOTH} if block 0 -59 4 {CLOTH}")
    s.time("no_sleep", "15000..15600")
    s.shot("disabled")
    s.cmd("setblock 3 -59 4 air")
    s.wait(20)
    s.cmd("tp @p 1.9 -60 4.5")
    s.wait(40)
    s.count("collected", CLOTH, 2)
    s.count("unattached", ROPE, 1)
    s.check("empty", "if block 0 -59 4 air if block 1 -59 4 air if block 2 -59 4 air "
            f"if block -1 -59 4 {ROPE}[connected=false] unless entity @e[type=item]")


def storms(s):
    # A real thunderstorm can open the host's sleep window at midday.
    # Hold the sleep vote open, then let the world itself cancel the rest.
    s.start(2000)
    s.cmd("weather thunder", "gamerule players_sleeping_percentage 101")
    s.wait(160)
    s.place([0, -61, -1])
    s.check("storm_sleep", LYING + " " + halves() + " " + SPAWN)
    s.count("kept_one", BAG, 1)
    s.shot("thunder")
    s.wait(110)
    s.check("waiting_for_weather", LYING)
    s.cmd("weather clear")
    s.wait(165)
    s.check("clear_wakes", AWAKE + " " + EMPTY + " " + SPAWN)
    s.time("still_day", "2000..3000")
    s.count("storm_refund", BAG, 2)
    s.check("none_left", "unless entity @e[type=item]")
    s.shot("clear")


def supports(s):
    # Stress both orientations at the chunk boundary. Alternate which
    # half carries the drop, then remove a wall for all eight spans at once.
    s.start(2000)
    s.cmd("fill -2 -59 -7 -2 -59 7 oak_log", "fill 3 -59 -7 3 -59 7 stone",
          f"item replace entity @p hotbar.0 with {CLOTH} 8")
    rows = list(range(-7, 8, 2))
    for i, z in enumerate(rows):
        near, direction, yaw = (2, "west", -90) if i % 2 else (-1, "east", 90)
        s.cmd(f"setblock -1 -59 {z} {ROPE}[facing=east]", f"setblock 2 -59 {z} {ROPE}[facing=west]",
              f"tp @p 0.5 -60 {z+0.5} {yaw} 6")
        s.wait(12)
        s.place([near, -59, z], direction)
    # Input packets and harness commands can arrive on different ticks.
    # Verify that all eight spans exist together before removing the wall.
    s.wait(25)
    for i, z in enumerate(rows):
        direction = "west" if i % 2 else "east"
        s.check(f"bridge_{i}", f"if block 0 -59 {z} {CLOTH}[facing={direction}] "
                f"if block 1 -59 {z} {CLOTH}[facing={direction}] if block -1 -59 {z} {ROPE}[connected=true] "
                f"if block 2 -59 {z} {ROPE}[connected=true]")
    s.count("all_eight", CLOTH, 0)
    s.cmd("tp @p 0.5 -60 10.5 180 5")
    s.wait(12)
    s.shot("row")
    s.cmd("fill -2 -59 -7 -2 -59 7 air replace oak_log")
    s.wait(30)
    for i, z in enumerate(rows):
        s.check(f"free_{i}", f"if block -2 -59 {z} air if block -1 -59 {z} air if block 0 -59 {z} air "
                f"if block 1 -59 {z} air if block 2 -59 {z} {ROPE}[connected=false]")
    s.shot("released")
    s.cmd("tp @e[type=item] 0.5 -60 10.5")
    s.wait(30)
    s.count("eight_cloths", CLOTH, 8)
    s.count("eight_pins", ROPE, 8)
    # An unattached rope must also notice the loss of its support even
    # when the neighbor callback still sees the previous wall.
    s.cmd("fill 3 -59 -7 3 -59 7 air replace stone")
    s.wait(30)
    for i, z in enumerate(rows):
        s.check(f"loose_{i}", f"if block 3 -59 {z} air if block 2 -59 {z} air")
    s.cmd("tp @e[type=item] 0.5 -60 10.5")
    s.wait(30)
    s.count("sixteen_pins", ROPE, 16)
    s.check("no_extras", "unless entity @e[type=item]")


def blast(s):
    # Let a real explosion process all the cells in its own order. Verify
    # default drop behavior and give the player resistance to isolate item accounting.
    s.start()
    s.cmd("gamerule players_sleeping_percentage 101",
          "execute store result score #decay camp run gamerule tnt_explosion_drop_decay",
          "effect give @p resistance infinite 4 true", "fill -7 -61 -7 7 -61 7 obsidian")
    s.check("drop_decay_off", "if score #decay camp matches 0")
    s.wait(18)
    s.place([0, -61, -1])
    s.check("bag_rest", LYING + " " + halves())
    s.wait(5)
    s.cmd("summon tnt 0.5 -59 0 {fuse:32s}")
    s.wait(12)
    s.check("primed", "if entity @e[type=tnt]")
    s.wait(95)
    s.check("bag_blast", AWAKE + " " + EMPTY + " " + SPAWN + " unless entity @e[type=tnt]")
    s.cmd("tp @p 0.5 -60 -2.5 0 38", "execute if entity @e[type=item] run tp @e[type=item] 0.5 -60 -2.5")
    s.wait(32)
    s.count("bag_total", BAG, 2)
    s.check("nothing_spilled", "unless entity @e[type=item]")
    s.shot("ground")
    s.cmd("setblock -2 -59 0 obsidian", "setblock 3 -59 0 obsidian",
          f"setblock -1 -59 0 {ROPE}[facing=east]", f"setblock 2 -59 0 {ROPE}[facing=west]",
          f"item replace entity @p hotbar.1 with {CLOTH} 2", "tp @p 0.5 -60 0.5 90 6")
    s.wait(22)
    s.place([-1, -59, 0], "east", 1)
    s.cmd("tp @p 0.5 -60 -2.5 0 10.45")
    s.key("3")
    s.wait(12)
    s.click([0.5, -58.94, 0.5])
    s.check("cloth_rest", LYING + f" if block 0 -59 0 {CLOTH}[part=foot] if block 1 -59 0 {CLOTH}[part=head]")
    s.wait(7)
    s.cmd("summon tnt 1 -58 0.5 {fuse:32s}")
    s.wait(105)
    s.check("cloth_blast", AWAKE + " " + SPAWN + " if block -1 -59 0 air if block 0 -59 0 air "
            "if block 1 -59 0 air if block 2 -59 0 air unless entity @e[type=tnt]")
    s.cmd("tp @p 0.5 -60 -2.5 0 38", "execute if entity @e[type=item] run tp @e[type=item] 0.5 -60 -2.5")
    s.wait(30)
    s.count("cloth_total", CLOTH, 2)
    s.count("pin_total", ROPE, 2)
    s.count("still_two", BAG, 2)
    s.check("nothing_left", "unless entity @e[type=item]")
    s.time("still_night", "15000..16000")
    s.shot("posts")


def expiry(s):
    # In this world a hammock does not reset the phantom timer. The wait
    # after a successful skip applies to both kinds of gear for this player.
    posts(s)
    s.cmd("scoreboard objectives add phantom minecraft.custom:minecraft.time_since_rest",
          "time set 20000")
    s.wait(40)
    s.cmd("execute store result score #timer camp run scoreboard players get @p phantom")
    s.check("running_timer", "if score #timer camp matches 20..")
    s.click([1.5, -58.94, 4.5])
    s.check("hammock_rest", LYING)
    s.wait(125)
    s.check("rest_over", AWAKE + " " + SPAWN + f" if block 0 -59 4 {CLOTH}")
    s.time("hammock_dawn", "0..550")
    s.check("unchanged_phantoms", "if score @p phantom >= #timer camp")
    # A daylight command changes the time of day, not world age.
    s.cmd("time set 15000", "tp @p 0.5 -60 -2.5 0 38", f"item replace entity @p hotbar.0 with {BAG} 2")
    s.wait(16)
    s.place([0, -61, -1])
    s.check("bag_wait", AWAKE + " " + halves() + " " + SPAWN)
    s.count("still_placed", BAG, 1)
    s.shot("waiting")
    s.key("3")
    s.wait(224)
    s.click([0.5, -59.82, -0.5])
    s.check("bag_ready", LYING + " " + halves())
    s.wait(125)
    s.time("bag_dawn", "0..550")
    s.check("allowed_reset", "if score @p phantom matches 0..180")
    s.check("ended", AWAKE + " " + EMPTY + " " + SPAWN + " unless entity @e[type=item]")
    s.count("recovered_bag", BAG, 2)
    s.shot("refreshed")


def expedition(s):
    # Put home well outside the spawn area. Move on foot, then cross into
    # another region. Check the old chunks really unload in both directions.
    home = 'if data entity @p {respawn:{pos:[I;2047,-60,2049],dimension:"minecraft:overworld"}} '
    home += 'unless data entity @p {respawn:{forced:1b}}'
    camp = "-4096.5 -60 -2050.5"
    town = "2047.5 -60 2049.5"
    cleared = "if block -4097 -60 -2049 air if block -4097 -60 -2048 air"
    s.cmd("gamerule advance_time true", "gamerule immediate_respawn true",
          "time set 2000", "scoreboard objectives add camp dummy", "gamemode survival @p",
          "execute store result score #keep camp run gamerule keep_inventory",
          "tp @p 2047.5 -60 2046.5 0 38", "item replace entity @p hotbar.0 with red_bed")
    s.wait(95)
    s.check("keep_gear", "if score #keep camp matches 1")
    s.place([2047, -61, 2048])
    s.click([2047.5, -59.45, 2048.5])
    s.check("registered", home + " if block 2047 -60 2049 red_bed[part=head]")
    s.cmd("tp @p 2047.5 -60 2046.5 180 0", f"item replace entity @p hotbar.0 with {BAG} 2")
    s.wait(10)
    s.key("w", "down")
    s.wait(90)
    s.key("w", "up")
    s.check("walking", f"positioned {town} if entity @p[distance=14..40] " + home)
    s.shot("journey")
    s.cmd(f"tp @p {camp} 0 38", "time set 15000")
    s.wait(260)
    s.check("distant", "unless loaded 2047 -60 2049 if loaded -4097 -60 -2049 " + home)
    s.place([-4097, -61, -2049])
    s.check("across_chunks", LYING + " " + home + f" if block -4097 -60 -2049 {BAG}[part=foot] "
            f"if block -4097 -60 -2048 {BAG}[part=head]")
    s.count("one_packed", BAG, 1)
    s.wait(130)
    s.time("new_day", "0..550")
    s.check("clear_site", AWAKE + " " + home + " " + cleared + " unless entity @e[type=item]")
    s.count("both_packed", BAG, 2)
    s.cmd("kill @p")
    s.wait(260)
    s.check("bed_again", f"positioned {town} if entity @p[distance=..2.7] " + home +
            " if block 2047 -60 2049 red_bed[part=head] unless loaded -4097 -60 -2049")
    s.shot("homestead")
    s.cmd(f"tp @p {camp} 0 38")
    s.wait(105)
    s.check("revisited", home + " " + cleared + " unless entity @e[type=item]")
    s.count("retained", BAG, 2)
    s.shot("revisit")


SCENES = {scene.__name__: scene for scene in (
    travel, forced, injury, rigging, hazards, steady, options, manual, recipes, filtered, protection,
    travel_real, no_spawn, overflow, sit, water, sweep, death, home_bed, crosswise, colors, dye_data,
    help_text, evicted, recall, changeover, early_exit, creative, crossing, restricted, supports, storms,
    blast, expiry, expedition,
)}


def source(args):
    if not args.sit:
        return args.mod.resolve()
    # Repeating --mod starts separate games. Stage sibling packages so the
    # compiler fuses both into one runtime without touching either checkout.
    root = args.out.resolve() / "compatibility"
    if args.registry_build and not all((path / "content.mcnt").is_file() for path in (args.mod, args.sit)):
        raise ValueError("Registry mode needs both unpacked packages, including Sit's entity export")
    if root.exists():
        raise FileExistsError(root)
    for path, module in [(args.mod, "comforts"), (args.sit, "marrow-sit")]:
        if not (path / "marrow.blood").is_file():
            raise ValueError("Combined runs require two source modules")
        stage = root / module
        stage.mkdir(parents=True)
        for name in ["assets", "data", "src", "resourcepacks"]:
            if (path / name).is_dir():
                shutil.copytree(path / name, stage / name)
        for entry in path.iterdir():
            if entry.is_file() and (entry.suffix in (".blood", ".mcnt")
                                    or entry.name.startswith(("LICENSE", "NOTICE", "COPYING"))):
                shutil.copyfile(entry, stage / entry.name)
    return root


def run(args, scene):
    out = args.out.resolve()
    scenario = scene.write(out / "scenarios", args.render == "software")
    if args.generate_only:
        print(scenario)
        return
    dest = out / scene.name
    if dest.exists():
        raise FileExistsError(dest)
    command = ["marrow-fleet", "run", "--mod", str(source(args)),
               "--marrow-runtime", "0.3.26", "--hosts", args.hosts, "--kind", "client",
               "--scenario", str(scenario), "--render", args.render, "--timeout", "330",
               "--out-dir", str(dest)]
    config = {
        "comforts_options": "wake", "comforts_early_exit": "wake", "comforts_manual": "manual",
        "comforts_filtered": "manual", "comforts_restricted": "manual", "comforts_expiry": "dawn",
    }.get(scene.name)
    if config:
        path = Path(__file__).with_name(config + ".bcfg.txt").resolve()
        command.extend(["--mod-config", str(path) + "=comforts.bcfg"])
    if args.sit:
        command.extend(["--expect-log", "Sit initialized"])
    for marker in scene.markers:
        command.extend(["--expect-log", "] " + marker])
    for key in ERRORS:
        command.extend(["--forbid-log", key])
    if args.registry_build:
        command.append("--registry-build")
    subprocess.run(command, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hosts")
    parser.add_argument("--mod", type=Path, default=BASE / "mod")
    parser.add_argument("--registry-build", action="store_true", help="Compile an unpacked release in strict registry mode")
    parser.add_argument("--sit", type=Path)
    parser.add_argument("--render", choices=["auto", "software", "gpu", "headless"], default="auto")
    parser.add_argument("--generate-only", action="store_true")
    parser.add_argument("scene", choices=list(SCENES), nargs="+")
    args = parser.parse_args()
    if not args.hosts and not args.generate_only:
        parser.error("--hosts is required for live runs")
    if args.sit and len(args.scene) > 1:
        parser.error("Use one scene per combined run")
    if "sit" in args.scene and not (args.sit or args.generate_only):
        parser.error("The sit scene needs --sit with a source module directory")
    for name in args.scene:
        scene = Scene(name)
        SCENES[name](scene)
        run(args, scene)
