"""Two real clients with server-side assertions and explicit synchronization."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from client import BAG, BASE, CLOTH, ERRORS, ROPE, source

BLUE = "comforts:sleeping_bag_blue"
DENY = [*ERRORS, "QUARANTINE", "Error loading", "Failed to parse recipe", "Failed to parse data"]
SERVER_DENY = DENY + ["Exception", "/ERROR]", "Unknown or incomplete command", "That position is not loaded",
                      "Failed to set block", "Could not set the block", "No blocks were filled", "Incorrect argument"]
A = "CamperOne"
B = "CamperTwo"
FLOOR = 219
Y = FLOOR + 1


class Client:
    def __init__(self, name):
        self.name = name
        self.steps = []
        self.shots = []
        self.markers = []

    def step(self, kind, **kwargs):
        self.steps.append(dict(type=kind, **kwargs))

    def wait(self, ms):
        self.step("wait", ms=ms)

    def cmd(self, *commands):
        for text in commands:
            self.step("server_cmd", text=text, wait_ms=125)

    def check(self, label, cond):
        marker = "CF_MP_" + label.upper()
        assert marker not in self.markers
        self.step("server_cmd", text=f"execute {cond} run say {marker}",
                  expect_log="[Server] " + marker, wait_ms=150, timeout_ms=7000)
        self.markers.append(marker)

    def count(self, label, name, item, count):
        self.cmd(f"execute store result score #count camp run clear {name} {item} 0")
        self.check(label, f"if score #count camp matches {count}")

    def key(self, key):
        self.step("key", key=key, action="tap", hold_ticks=2)
        self.wait(300)

    def look(self, point):
        self.step("look", at=point)
        self.wait(450)

    def click(self, point, button="right", hold=2):
        self.look(point)
        self.step("click", button=button, action="tap", hold_ticks=hold, x=480, y=270)
        self.wait(800)

    def sight(self, label):
        self.step("screenshot", file=label + ".png")
        self.shots.append(label + ".png")

    def place(self, x, z, slot=0):
        self.step("select_hotbar", slot=slot)
        self.step("place", pos=[x, FLOOR, z], face="up", hotbar_slot=slot)
        self.wait(850)

    def write(self, directory):
        directory.mkdir(exist_ok=True, parents=True)
        path = directory / (self.name + ".json.txt")
        path.write_text(json.dumps(dict(name=self.name, forbid_logs=DENY,
                                        expect_shots=self.shots, steps=self.steps), indent=2) + "\n")
        return path


def sync(a, b, name):
    for client in (a, b):
        client.step("barrier", name=name, timeout_ms=240000)


def spawn(name):
    return f'if data entity {name} {{respawn:{{pos:[I;6,{Y},6],forced:1b,dimension:"minecraft:overworld"}}}}'


def setup(a, b):
    sync(a, b, "joined")
    a.cmd("difficulty peaceful", "gamerule players_sleeping_percentage 100", "gamerule advance_time true",
          "time set 15000", "weather clear", "scoreboard objectives add camp dummy",
          "fill -9 219 -9 9 219 9 smooth_stone", "gamemode survival @a", "spawnpoint @a 6 220 6",
          f"tp {A} 0.5 220 -2.5 0 38", f"tp {B} 0.5 220 2.5 180 38",
          f"item replace entity {A} hotbar.0 with {BAG} 2", f"item replace entity {B} hotbar.0 with {BLUE} 2")
    sync(a, b, "equipped")
    for client in (a, b):
        client.step("assert_state", path="client.player.pos.1", equals=220, timeout_ms=55000)
        client.step("wait", frames=20, timeout_ms=60000)
        client.wait(900)
    b.step("select_hotbar", slot=8)
    sync(a, b, "ready")


def contested(a, b):
    a.place(0, -1)
    a.check("first", f"if data entity {A} sleeping_pos unless data entity {B} sleeping_pos")
    a.sight("waiting")
    sync(a, b, "first_asleep")
    b.click([0.14, 220.18, 0.85])
    b.check("exclusive", f"unless data entity {B} sleeping_pos if data entity {A} sleeping_pos")
    b.check("first_spawn", spawn(A))
    b.check("other_spawn", spawn(B))
    b.sight("occupied")
    b.cmd("setblock 0 220 0 air destroy")
    b.wait(1150)
    b.check("interrupted", f"unless data entity {A} sleeping_pos if block 0 220 -1 air if block 0 220 0 air")
    b.cmd(f"tp {A} 0.5 220 0.5")
    b.wait(1500)
    b.count("recovered", A, BAG, 2)
    b.check("singular", "unless entity @e[type=item]")
    b.cmd(f"tp {A} 0.5 220 -2.5 0 38", f"tp {B} 3.5 220 -2.5 0 38", "time set 15000")
    b.wait(800)
    sync(a, b, "again")
    a.place(0, -1)
    a.check("again", f"if data entity {A} sleeping_pos")
    sync(a, b, "second_bag")
    b.place(3, -1)
    b.check("both", f"if data entity {A} sleeping_pos if data entity {B} sleeping_pos")
    b.wait(6200)
    b.cmd("execute store result score #time camp run time query day")
    b.check("morning", f"if score #time camp matches 0..800 unless data entity {A} sleeping_pos "
            f"unless data entity {B} sleeping_pos")
    b.check("spawn_after", spawn(A) + " " + spawn(B))
    b.count("one_stack", A, BAG, 2)
    b.count("two_stack", B, BLUE, 2)
    b.check("empty", "if block 0 220 -1 air if block 0 220 0 air if block 3 220 -1 air if block 3 220 0 air")
    b.sight("dawn")
    sync(a, b, "done")


def poses(a, b):
    a.cmd("gamerule players_sleeping_percentage 101", "time set 13400", f"gamemode spectator {B}",
          f"effect give {B} night_vision infinite 0 true",
          "fill -5 219 -5 5 219 5 sea_lantern", f"tp {B} 0.5 223 0.5 0 90")
    b.key("f1")
    a.wait(1500)
    a.sight("setup")
    for name, x, z, yaw, dx, dz in [("south", 0, -1, 0, 0, 1), ("east", -1, 0, -90, 1, 0),
                                    ("north", 0, 1, 180, 0, -1), ("west", 1, 0, 90, -1, 0)]:
        a.cmd(f"tp {A} {x+0.5-dx*2} 220 {z+0.5-dz*2} {yaw} 38")
        a.wait(800)
        a.place(x, z)
        a.check("lying_" + name, f"if data entity {A} sleeping_pos if block 0 220 0 {BAG}[facing={name},part=head]")
        sync(a, b, name + "_rest")
        b.wait(950)
        b.sight(name)
        sync(a, b, name + "_shot")
        a.cmd(f"damage {A} 1 minecraft:generic")
        a.wait(950)
        a.check("clear_" + name, f"unless data entity {A} sleeping_pos if block 0 220 0 air")
    sync(a, b, "done")


def reconnect(a, b):
    a.cmd("gamerule players_sleeping_percentage 101")
    a.place(0, -1)
    a.check("before_disconnect", f"if data entity {A} sleeping_pos")
    a.count("inventory_before", A, BAG, 1)
    a.sight("asleep")
    sync(a, b, "before_disconnect")
    a.step("disconnect")
    sync(a, b, "offline")
    b.cmd("save-all flush")
    b.wait(900)
    b.sight("offline")
    b.cmd(f"execute if block 0 220 0 {BAG} run say CF_OFFLINE_IN_WORLD",
          "execute if block 0 220 0 air run say CF_OFFLINE_PACKED")
    sync(a, b, "saved")
    a.step("reconnect", timeout_ms=125000)
    a.step("wait", frames=35, timeout_ms=55000)
    a.wait(1000)
    a.check("back", f"unless data entity {A} sleeping_pos " + spawn(A))
    a.sight("rejoined")
    sync(a, b, "rejoined")
    b.cmd(f"tp {A} 0.5 220 -2.5 0 38",
          f"execute if block 0 220 0 {BAG} run setblock 0 220 0 air destroy")
    b.wait(1100)
    b.cmd(f"tp {A} 0.5 220 -0.5")
    b.wait(1200)
    b.count("exact_count", A, BAG, 2)
    b.check("rejoin_empty", "if block 0 220 -1 air if block 0 220 0 air unless entity @e[type=item]")
    b.cmd(f"tp {B} 0.5 220 -2.5 0 38", f"tp {A} 3.5 220 2.5")
    b.wait(600)
    b.place(0, -1)
    b.check("other_player", f"if data entity {B} sleeping_pos")
    b.cmd(f"damage {B} 1 minecraft:generic")
    b.wait(900)
    b.count("other_refund", B, BLUE, 2)
    b.check("other_clean", f"unless data entity {B} sleeping_pos if block 0 220 -1 air if block 0 220 0 air")
    sync(a, b, "done")


def rigged(a, b):
    a.cmd("gamerule players_sleeping_percentage 101", "fill -2 220 0 -2 223 0 oak_log",
          "fill 3 220 0 3 223 0 stone", f"setblock -1 221 0 {ROPE}[facing=east]",
          f"setblock 2 221 0 {ROPE}[facing=west]", f"tp {A} 0.5 220 0.5 -90 6",
          f"tp {B} 1.5 220 2.5 180 15", f"item replace entity {A} hotbar.0 with {CLOTH} 2")
    a.wait(950)
    a.step("place", pos=[2, 221, 0], face="west", hotbar_slot=0)
    a.wait(850)
    a.check("suspended", f"if block 1 221 0 {CLOTH}[part=foot,facing=west] "
            f"if block 0 221 0 {CLOTH}[part=head,facing=west]")
    a.count("one_used", A, CLOTH, 1)
    a.cmd(f"tp {A} 0.5 220 -1.5 0 15")
    a.step("select_hotbar", slot=8)
    a.wait(850)
    a.click([0.5, 221.06, 0.5])
    a.check("aloft", f"if data entity {A} sleeping_pos")
    sync(a, b, "lying")
    b.click([1.5, 221.06, 0.5])
    b.check("exclusive_cloth", f"unless data entity {B} sleeping_pos if data entity {A} sleeping_pos")
    b.sight("already_in_use")
    b.cmd("setblock 3 221 0 air")
    b.wait(2000)
    b.check("off", f"unless data entity {A} sleeping_pos if block -1 221 0 {ROPE}[connected=false] "
            "if block 2 221 0 air if block 1 221 0 air if block 0 221 0 air")
    b.cmd(f"tp {B} 0.5 220 3.5", f"tp {A} 1.9 220 0.5")
    b.wait(1650)
    b.count("exact_cloth", A, CLOTH, 2)
    b.count("exact_anchor", A, ROPE, 1)
    b.check("no_more", "unless entity @e[type=item]")
    b.check("no_transfer", f'unless data entity {B} Inventory[{{id:"{CLOTH}"}}] '
            f'unless data entity {B} Inventory[{{id:"{ROPE}"}}]')
    b.check("personal_spawns", spawn(A) + " " + spawn(B))
    b.sight("support_removed")
    sync(a, b, "done")


def reboot(a, b, mode):
    # Restart only the dedicated JVM created for this scenario. Flush player
    # storage and chunks while clients are online, even in the hard-stop case.
    sync(a, b, "save")
    a.step("restart_server", mode=mode, flush=True, timeout_ms=165000)
    sync(a, b, "running")
    for client in (a, b):
        client.step("reconnect", timeout_ms=165000)
        client.step("wait", frames=30, timeout_ms=65000)
        client.wait(950)
    sync(a, b, "rejoined")
    a.check("spawn_on_disk", spawn(A) + " " + spawn(B))


def flushed(a, b):
    a.cmd("gamerule players_sleeping_percentage 101")
    a.place(0, -1)
    a.check("flush_active", f"if data entity {A} sleeping_pos if block 0 220 0 {BAG}[part=head]")
    a.count("debit_before_stop", A, BAG, 1)
    a.sight("uninterrupted")
    reboot(a, b, "kill")
    a.check("restored", f"unless data entity {A} sleeping_pos if block 0 220 -1 {BAG}[part=foot,portable=true] "
            f"if block 0 220 0 {BAG}[part=head,portable=true]")
    a.count("debit_after_stop", A, BAG, 1)
    a.cmd(f"tp {B} 4.5 220 4.5", f"tp {A} 0.5 220 -2.5 0 37")
    a.step("select_hotbar", slot=8)
    a.wait(1100)
    a.click([0.5, 220.18, -0.5])
    a.check("bed_reusable", f"if data entity {A} sleeping_pos")
    a.cmd(f"damage {A} 1 minecraft:generic")
    a.wait(1000)
    a.count("one_after_wake", A, BAG, 2)
    a.count("b_kept_stack", B, BLUE, 2)
    a.check("recovered", f"unless data entity {A} sleeping_pos if block 0 220 -1 air "
            "if block 0 220 0 air unless entity @e[type=item]")
    a.sight("woke_again")
    sync(a, b, "done")


def recovery(a, b):
    a.cmd("gamerule players_sleeping_percentage 50")
    a.place(0, -1)
    a.check("solo_sleep", f"if data entity {A} sleeping_pos unless data entity {B} sleeping_pos")
    a.wait(6450)
    a.cmd("execute store result score #time camp run time query day")
    a.check("solo_skip", f"if score #time camp matches 0..800 unless data entity {A} sleeping_pos "
            "if block 0 220 -1 air if block 0 220 0 air")
    a.count("before_restart", A, BAG, 2)
    a.sight("daylight")
    reboot(a, b, "clean")
    a.cmd("time set 15000", "gamerule players_sleeping_percentage 101",
          f"tp {A} 0.5 220 -2.5 0 38", f"tp {B} 3.5 220 -2.5 0 38")
    a.wait(1200)
    a.place(0, -1)
    a.check("rest_persisted", f"unless data entity {A} sleeping_pos if block 0 220 -1 {BAG}[part=foot] "
            f"if block 0 220 0 {BAG}[part=head]")
    a.sight("well_rested")
    sync(a, b, "checked_first")
    b.place(3, -1)
    b.check("independent", f"if data entity {B} sleeping_pos unless data entity {A} sleeping_pos")
    b.cmd(f"damage {B} 1 minecraft:generic", "setblock 0 220 -1 air destroy", f"tp {A} 0.5 220 -0.5")
    b.wait(1700)
    b.count("after_cooldown", A, BAG, 2)
    b.count("other_camper", B, BLUE, 2)
    b.check("no_litter", "unless entity @e[type=item] if block 3 220 -1 air if block 3 220 0 air")
    b.sight("independent")
    sync(a, b, "done")


def racing(a, b):
    a.cmd("time set 2000", "fill -2 220 0 -2 223 0 oak_log", "fill 3 220 0 3 223 0 stone",
          f"setblock -1 221 0 {ROPE}[facing=east]", f"setblock 2 221 0 {ROPE}[facing=west]",
          f"tp {A} 0.45 220 0.5 90 8", f"tp {B} 1.55 220 0.5 -90 8",
          f"item replace entity @a hotbar.0 with {CLOTH} 2")
    sync(a, b, "positions")
    for client in (a, b):
        client.step("select_hotbar", slot=0)
        client.wait(950)
    sync(a, b, "hang")
    a.step("place", pos=[-1, 221, 0], face="east", hotbar_slot=0)
    b.step("place", pos=[2, 221, 0], face="west", hotbar_slot=0)
    sync(a, b, "clicked")
    a.wait(1300)
    a.check("one_span", f"if block -1 221 0 {ROPE}[connected=true] if block 2 221 0 {ROPE}[connected=true] "
            f"if block 0 221 0 {CLOTH} if block 1 221 0 {CLOTH} unless entity @e[type=item]")
    a.count("one_cost", "@a", CLOTH, 3)
    a.sight("one_span")
    a.cmd("setblock -1 221 0 air destroy", f"tp {A} -0.6 220 0.5", f"tp {B} 1.2 220 0.5")
    a.wait(2000)
    a.count("one_return", "@a", CLOTH, 4)
    a.count("one_fastener", "@a", ROPE, 1)
    a.check("one_remaining", f"if block -1 221 0 air if block 0 221 0 air if block 1 221 0 air "
            f"if block 2 221 0 {ROPE}[connected=false] unless entity @e[type=item]")
    a.check("unchanged", spawn(A) + " " + spawn(B))
    a.sight("unrigged")
    sync(a, b, "done")


def mixed_beds(a, b):
    # Confirm compatibility with the native sleep vote and spawn rules.
    a.cmd(f"tp {B} 3.5 220 -2.5 0 38", f"item replace entity {B} hotbar.1 with red_bed")
    sync(a, b, "separate")
    b.wait(1000)
    b.place(3, -1, slot=1)
    b.check("bed_ready", "if block 3 220 0 red_bed[part=head] if block 3 220 -1 red_bed[part=foot]")
    sync(a, b, "placed")
    a.place(0, -1)
    a.check("one_waiting", f"if data entity {A} sleeping_pos unless data entity {B} sleeping_pos")
    a.wait(5400)
    a.check("waiting_for_bed", f"if data entity {A} sleeping_pos")
    sync(a, b, "waiting")
    b.click([3.5, 220.55, -0.5])
    home = f'if data entity {B} {{respawn:{{pos:[I;3,220,0],dimension:"minecraft:overworld"}}}} ' \
           f'unless data entity {B} {{respawn:{{forced:1b}}}}'
    b.check("both_in_bed", f"if data entity {A} sleeping_pos if data entity {B} sleeping_pos")
    b.sight("combined")
    b.wait(6400)
    b.cmd("execute store result score #time camp run time query day")
    b.check("combined_skip", f"if score #time camp matches 0..800 unless data entity {A} sleeping_pos "
            f"unless data entity {B} sleeping_pos if block 0 220 -1 air if block 0 220 0 air "
            "if block 3 220 0 red_bed[part=head] if block 3 220 -1 red_bed[part=foot]")
    b.check("separate_homes", spawn(A) + " " + home)
    b.count("bag_return", A, BAG, 2)
    b.count("other_gear", B, BLUE, 2)
    b.sight("shared_dawn")
    sync(a, b, "done")


def late_view(a, b):
    # A second player joins after the first has already gone to sleep.
    # The spectator receives one orientation hint as tracking starts.
    a.cmd("gamerule players_sleeping_percentage 101", "time set 13800",
          f"tp {A} -2.5 220 0.5 -90 38", f"gamemode spectator {B}",
          f"effect give {B} night_vision infinite 0 true",
          "fill -4 219 -4 4 219 4 sea_lantern", f"tp {B} 0.5 223 0.5 0 90")
    sync(a, b, "camera")
    b.wait(600)
    b.step("disconnect")
    sync(a, b, "absent")
    a.wait(1000)
    a.place(-1, 0)
    a.check("before_arrival", f"if data entity {A} sleeping_pos if block 0 220 0 {BAG}[facing=east,part=head]")
    a.sight("waiting")
    sync(a, b, "sleeping")
    b.step("reconnect", timeout_ms=125000)
    b.step("wait", frames=35, timeout_ms=55000)
    b.key("f1")
    b.wait(1300)
    b.check("after_arrival", f"if data entity {A} sleeping_pos unless data entity {B} sleeping_pos")
    b.sight("late")
    b.cmd(f"tp {B} 0 221.5 -3 0 13")
    b.wait(1800)
    b.sight("late_side")
    b.wait(500)
    sync(a, b, "arrived")
    a.cmd(f"damage {A} 1 minecraft:generic")
    a.wait(1100)
    a.check("not_asleep", f"unless data entity {A} sleeping_pos if block -1 220 0 air if block 0 220 0 air")
    a.count("unpacked_once", A, BAG, 2)
    a.check("normal_home", spawn(A) + " " + spawn(B))
    sync(a, b, "ended")
    b.wait(500)
    b.sight("awake")
    sync(a, b, "done")


def rest_timer(a, b):
    # Run the customized hours and phantom checks on a dedicated server.
    # Both clients keep their normal defaults. Only the server has a preset.
    a.cmd("gamerule players_sleeping_percentage 50", "scoreboard objectives add phantom minecraft.custom:minecraft.time_since_rest",
          "fill -2 220 0 -2 223 0 oak_log", "fill 3 220 0 3 223 0 stone",
          f"setblock -1 221 0 {ROPE}[facing=east]", f"setblock 2 221 0 {ROPE}[facing=west]",
          f"tp {A} 0.5 220 0.5 -90 6", f"tp {B} 0.5 220 3.5 180 15",
          f"item replace entity {A} hotbar.1 with {CLOTH}", "time set 18500")
    a.wait(1000)
    a.step("place", pos=[2, 221, 0], face="west", hotbar_slot=1)
    a.wait(1050)
    a.check("rigged", f"if block 0 221 0 {CLOTH}[part=head] if block 1 221 0 {CLOTH}[part=foot]")
    a.cmd(f"tp {A} 0.5 220 -1.5 0 15", f"execute store result score #timer camp run scoreboard players get {A} phantom")
    a.check("timer_running", "if score #timer camp matches 20..")
    a.step("select_hotbar", slot=8)
    a.wait(900)
    a.click([0.5, 221.06, 0.5])
    a.check("cloth_sleep", f"if data entity {A} sleeping_pos unless data entity {B} sleeping_pos")
    a.wait(6100)
    a.cmd("execute store result score #time camp run time query day")
    a.check("cloth_skip", f"if score #time camp matches 0..800 unless data entity {A} sleeping_pos "
            f"if score {A} phantom >= #timer camp if block 0 221 0 {CLOTH}")
    a.cmd("time set 15000", f"tp {A} 4.5 220 -2.5 0 38")
    a.wait(950)
    a.place(4, -1)
    a.check("bound", f"unless data entity {A} sleeping_pos if block 4 220 -1 {BAG}[part=foot] "
            f"if block 4 220 0 {BAG}[part=head]")
    a.count("debit", A, BAG, 1)
    a.sight("waiting")
    sync(a, b, "wait_started")
    b.cmd(f"tp {B} 0.5 220 -1.5 0 15")
    b.wait(850)
    b.click([0.5, 221.06, 0.5])
    b.check("unrestricted_peer", f"if data entity {B} sleeping_pos unless data entity {A} sleeping_pos")
    b.sight("allowed")
    b.cmd(f"damage {B} 1 minecraft:generic")
    b.wait(950)
    b.check("interrupted", f"unless data entity {B} sleeping_pos if block 0 221 0 {CLOTH}")
    sync(a, b, "peer_up")
    a.step("select_hotbar", slot=8)
    a.wait(14000)
    a.click([4.5, 220.18, -0.5])
    a.check("permitted", f"if data entity {A} sleeping_pos unless data entity {B} sleeping_pos")
    a.wait(6350)
    a.cmd("execute store result score #time camp run time query day")
    a.check("bag_skip", f"if score #time camp matches 0..800 unless data entity {A} sleeping_pos "
            f"if score {A} phantom matches 0..180 if block 4 220 -1 air if block 4 220 0 air")
    a.check("origins", spawn(A) + " " + spawn(B) + " unless entity @e[type=item]")
    a.count("returned", A, BAG, 2)
    a.count("untouched", B, BLUE, 2)
    a.sight("renewed")
    sync(a, b, "done")


SCENES = {scene.__name__: scene for scene in (
    contested, poses, reconnect, rigged, flushed, recovery, racing, mixed_beds, late_view, rest_timer,
)}


def run(args):
    root = args.out.resolve()
    a, b = Client(A), Client(B)
    setup(a, b)
    SCENES[args.scene](a, b)
    # Let the first client disconnect before the second one closes its socket.
    # Otherwise the server can send its departure message to a closing channel.
    a.step("disconnect", timeout_ms=65000)
    cmd = ["marrow-fleet", "run", "--hosts", args.hosts or "", "--marrow-runtime", "0.3.26",
           "--kind", "multiplayer", "--render", args.render, "--mod", str(source(args)),
           "--mp-width", "960", "--mp-height", "540", "--timeout", "570", "--level-type", "flat",
           "--out-dir", str(root / args.scene)]
    config = {"recovery": "recovery", "rest_timer": "dawn"}.get(args.scene)
    if config:
        file = Path(__file__).with_name(config + ".bcfg.txt").resolve()
        cmd.extend(["--mod-config", str(file) + "=comforts.bcfg"])
    if args.sit:
        cmd.extend(["--server-expect-log", "Sit initialized"])
    for participant in (a, b):
        path = participant.write(root / "scenarios")
        cmd.extend(["--client", participant.name + "=" + str(path)])
        for marker in participant.markers:
            cmd.extend(["--server-expect-log", "[Server] " + marker])
    for key in SERVER_DENY:
        cmd.extend(["--server-forbid-log", key])
    if not args.generate_only:
        if (root / args.scene).exists():
            raise FileExistsError(root / args.scene)
        if args.registry_build:
            cmd.append("--registry-build")
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hosts")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mod", type=Path, default=BASE / "mod")
    parser.add_argument("--registry-build", action="store_true", help="Compile an unpacked release in strict registry mode")
    parser.add_argument("--sit", type=Path)
    parser.add_argument("--render", choices=["auto", "headless", "gpu", "software"], default="auto")
    parser.add_argument("--generate-only", action="store_true")
    parser.add_argument("scene", choices=list(SCENES))
    args = parser.parse_args()
    if not args.hosts and not args.generate_only:
        parser.error("--hosts is required for live runs")
    run(args)
