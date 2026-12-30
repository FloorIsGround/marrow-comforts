"""Stage disposable in-game scenes. The only image output is Minecraft's framebuffer."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from client import BASE, ROPE
from multiplayer import Client, SERVER_DENY, sync

Y = 64
SEED = 151226
CAMERA = "Explorer"
A = "North"
PALETTE = ("white pink magenta purple light_gray red orange yellow gray green lime cyan "
           "black brown blue light_blue").split()


class Camera(Client):
    def __init__(self, width):
        super().__init__(CAMERA)
        # The entire set is built above a superflat world. Track only the
        # blocks we place so repeated canopy overlaps can skip empty writes.
        self.blocks = {}
        self.writes = 0
        self.mid = width // 4
        self.options_y = (width * 9 // 32) // 4 + 88
        self.cmd("difficulty peaceful", "gamerule advance_time false", "weather clear",
                 "time set 10500", f"gamemode spectator {CAMERA}",
                 f"tp {CAMERA} 0.5 {Y+3} 4 180 40")
        self.wait(1000)
        self.key("f1")

    def fov(self, value):
        # Use Options on this disposable client only. The Fleet GUI scale is two.
        self.key("escape")
        self.wait(400)
        self.step("click", x=self.mid - 50, y=self.options_y, button="left", space="gui")
        self.wait(600)
        self.step("assert_state", path="client.screen_class",
                  equals="net.minecraft.client.gui.screens.options.OptionsScreen")
        self.step("click", x=self.mid - 150 + round((value - 30) * 142 / 80),
                  y=39, space="gui", button="left")
        self.wait(500)
        self.step("assert_state", path="client.screen_widgets.1.label", equals=f"FOV: {value}")
        self.key("escape")
        self.key("escape")
        self.wait(800)

    def batch(self, item, coords, command):
        keep = item.endswith(" keep")
        item = item.removesuffix(" keep")
        changed = 0
        for cell in coords:
            old = self.blocks.get(cell, "air")
            if old == item or keep and old != "air":
                continue
            self.blocks[cell] = item
            changed += 1
        if not changed:
            return
        # Let the server drain the block-change ring between large fills.
        if self.writes + changed > 2500:
            self.wait(900)
            self.writes = 0
        self.step("server_cmd", text=command, wait_ms=15)
        self.writes += changed

    def block(self, x, y, z, item):
        self.batch(item, [(x, y, z)], f"setblock {x} {y+Y} {z} {item}")

    def fill(self, x1, y1, z1, x2, y2, z2, item):
        def span(a, b):
            return range(min(a, b), max(a, b) + 1)

        cells = ((x, y, z) for x in span(x1, x2) for y in span(y1, y2) for z in span(z1, z2))
        self.batch(item, cells, f"fill {x1} {y1+Y} {z1} {x2} {y2+Y} {z2} {item}")

    def shoot(self, label, x, eye, z, yaw, pitch, wait=1200):
        self.cmd(f"tp {CAMERA} {x:.3f} {Y+eye-1.62:.3f} {z:.3f} {yaw} {pitch}")
        self.wait(wait)
        self.step("wait", frames=12, timeout_ms=30000)
        self.sight(label)

    def hammock(self, x, y, z, color, facing="east"):
        assert facing in ("east", "west")
        item = f"comforts:hammock_{color}"
        for i in [0, 1]:
            part = "head" if (i == 1) == (facing == "east") else "foot"
            self.block(x+i, y, z, f"{item}[facing={facing},part={part}]")
        self.block(x-1, y, z, ROPE + "[facing=east,connected=true]")
        self.block(x+2, y, z, ROPE + "[facing=west,connected=true]")

    def bag(self, x, y, z, color, facing="north"):
        item = f"comforts:sleeping_bag_{color}"
        dx, dz = {"north": (0, 1), "east": (-1, 0), "south": (0, -1), "west": (1, 0)}[facing]
        self.block(x, y, z, f"{item}[facing={facing},part=head]")
        self.block(x+dx, y, z+dz, f"{item}[facing={facing},part=foot]")

    def spruce(self, x, y, z, height):
        self.fill(x, y, z, x, y + height - 1, z, "spruce_log")
        leaves = "spruce_leaves[persistent=true]"
        for level, r in enumerate([2, 1, 2, 1, 1, 0]):
            ly = y + height - 5 + level
            if r:
                self.fill(x-r, ly, z-1, x+r, ly, z+1, leaves + " keep")
                self.fill(x-1, ly, z-r, x+1, ly, z+r, leaves + " keep")
                if r == 1:
                    for dx, dz in [(-1, -1), (1, 1)]:
                        self.block(x+dx, ly, z+dz, "air")
            else:
                self.block(x, ly, z, leaves)


def clearing(c):
    # Keep the set compact enough to fit even when all of its setup
    # updates are mirrored before the first rendered frame.
    c.fill(-13, -1, -19, 13, -1, 7, "grass_block")
    c.fill(-13, 0, -19, 13, 0, -7, "grass_block")
    c.fill(-13, 1, -19, 13, 1, -11, "grass_block")
    c.fill(-13, 2, -19, 13, 2, -15, "grass_block")
    for x, z, h in [(-10, -14, 9), (-4, -15, 8), (1, -12, 10), (8, -11, 7),
                    (-9, -6, 9), (-6, -9, 7), (-2, -7, 9), (4, -8, 8), (9, -4, 8),
                    (-7, -2, 9), (6, -3, 8), (8, 2, 10), (-7, 4, 11), (-3, 0, 10), (2, 0, 11)]:
        c.spruce(x, int(z <= -7) + int(z <= -11) + int(z <= -15), z, h)
    for side in (-1, 1):
        c.fill(side*8, 0, -7, side*13, 0, 6, "grass_block keep")
        c.fill(side*10, 1, -7, side*13, 1, 6, "spruce_leaves[persistent=true] keep")
        for j in range(8):
            x, z = side*(7+j%2), -5+j
            c.block(x, 1, z, "spruce_leaves[persistent=true] keep")
            if j%3:
                c.block(x, 2, z, "spruce_leaves[persistent=true] keep")
    for x in range(-12, 13, 4):
        c.spruce(x, 3, -17, 7 + x%3)
    for x, z, w in [(-6, -6, 4), (-1, -5, 2), (3, -6, 4), (5, -4, 1), (-8, -4, 3)]:
        c.fill(x, 0, z, x+w, 0, z+1, "grass_block keep")
        c.fill(x, 1, z, x+w, 1, z, "spruce_leaves[persistent=true] keep")
        c.block(x+1, 1, z+1, "fern")
    for x, z in [(-1, -3), (2, -3), (0, -1), (4, -2), (-5, 0), (3, 3)]:
        c.block(x, 0, z, "fern")
    for x, z in [(-3, -2), (1, -3), (3, -1), (4, 2), (-4, 1)]:
        c.block(x, 0, z, "sweet_berry_bush[age=2]")
    for x, z in [(-4, -4), (1, -5), (3, -4), (5, 1), (4, 4), (-5, 1), (-5, -2), (-6, 4)]:
        c.fill(x, 0, z, x+1, 0, z+1, "spruce_leaves[persistent=true] keep")
        c.block(x, 1, z, "spruce_leaves[persistent=true]")
    for x, z in [(-3, 1), (-2, 1), (-3, 2), (-2, 3), (-1, 2), (-3, 3), (2, 1), (2, 2), (3, 1),
                 (-4, -1), (1, -2), (4, -1), (-2, -3)]:
        c.block(x, -1, z, "podzol")
    for x, z in [(-2, 2), (-1, 3), (1, 3), (2, 3), (3, 2), (3, 0), (4, -2)]:
        c.block(x, -1, z, "coarse_dirt")
    for x, z in [(-4, 2), (-2, -2), (0, -3), (-4, 0), (3, -2), (4, 1), (2, 4), (0, 4), (-3, 4),
                 (5, -1), (1, -4), (-5, -3), (-6, 2), (4, 3), (-1, -5)]:
        c.block(x, 0, z, "fern" if (x + z) % 2 else "short_grass")
    c.block(-2, 0, 2, "campfire[facing=east]")
    c.block(2, 0, 1, "barrel")
    c.block(2, 1, 1, "lantern")
    c.hammock(-1, 1, 0, "yellow")
    c.bag(0, 0, 1, "red")
    c.check("camp", f"if block 0 {Y} 1 comforts:sleeping_bag_red[part=head] "
            f"if block 0 {Y+1} 0 comforts:hammock_yellow[part=head] "
            f"if block -2 {Y+1} 0 {ROPE}[connected=true] if block 1 {Y+1} 0 {ROPE}[connected=true]")


def camp(c):
    clearing(c)
    c.cmd("time set 11800")
    c.wait(3300)
    c.shoot("camp", -1.43, 3.27, 4.86, -162, 34)
    c.shoot("fireside", -0.81, 2.61, 4.4, -166, 29)
    c.shoot("rest", 1.68, 2.42, 4.2, 151, 29)
    c.shoot("pine", 1.39, 2.73, 4.06, 154, 33)
    c.shoot("respite", 1.77, 2.05, 3.96, 149, 24)
    c.cmd("time set 12300")
    c.shoot("golden", 1.6, 2.58, 4.22, 153, 30)
    c.shoot("evening", 1.39, 2.73, 4.06, 154, 33)
    c.shoot("gear", -0.53, 2.25, 4.2, -167, 29)
    c.cmd("time set 12750")
    c.shoot("last-light", -1.43, 3.27, 4.86, -162, 34)
    c.shoot("dusk", 1.6, 2.38, 4.23, 153, 26)
    c.cmd("time set 4500")
    c.shoot("sun", -1.43, 3.27, 4.86, -162, 34)
    c.shoot("trail", -1.98, 3.9, 4.6, -154, 40)
    c.shoot("daylight", 1.39, 2.73, 4.06, 154, 33)
    c.shoot("day-camp", 1.6, 2.58, 4.22, 153, 30)
    c.shoot("bed", 0.5, 2.65, 2, 180, 90)
    c.shoot("cloth", 0, 4.1, 0.5, 180, 90)
    c.shoot("side", 0, 1.14, 3.1, 180, 2)
    c.shoot("knot", -1.5, 1.9, 1.7, 164, 26)
    c.cmd(f"setblock 0 {Y+1} 0 air")
    c.wait(650)
    c.check("coil", f"if block -2 {Y+1} 0 {ROPE}[connected=false]")
    c.shoot("coil", -1.5, 1.73, 1.4, 157, 25)
    c.shoot("nail", -0.91, 1.48, 0.5, 90, 15)


def embers(c):
    clearing(c)
    c.fov(50)
    c.cmd("time set 12900")
    c.wait(2800)
    c.shoot("ember", 1.5, 1.90, 4.9, 161, 20)
    c.shoot("dawnfire", 1.53, 1.96, 4.7, 160, 22)
    c.shoot("clearing", 1.50, 2.15, 4.87, 160, 23)
    c.shoot("nightfall", 1.38, 2.15, 4.97, 161, 23)
    c.shoot("hearth", 1.38, 2.4, 4.95, 161, 25)
    c.cmd("time set 13200")
    c.shoot("late", 1.5, 1.9, 4.9, 161, 20)
    c.shoot("twilight", 1.47, 2.03, 5.05, 161, 22)
    c.shoot("hike", 1.52, 2.25, 5.2, 161, 23)
    c.shoot("twilight-alt", 1.47, 2.03, 5.05, 161, 22)
    c.shoot("twilight-clear", 1.47, 2.03, 5.05, 161, 22)
    c.shoot("wood", 1.43, 2.25, 4.9, 161, 23)
    c.shoot("camping", 1.43, 2.23, 4.75, 160, 25)
    c.cmd("time set 11900")
    c.shoot("glow", 1.5, 1.9, 4.9, 161, 20)
    c.shoot("berry", 1.38, 2.29, 4.92, 161, 24)
    c.shoot("trunk", 1.15, 2.05, 5.12, 166, 20)
    c.cmd("time set 7000")
    c.shoot("tea", 1.50, 2.15, 4.87, 160, 23)
    c.shoot("grain", -1.5, 2.0, 2.25, 164, 17)


def fasteners(c):
    clearing(c)
    c.cmd("time set 6300", "gamerule block_drops false")
    c.block(-2, 0, 2, "air")
    c.fov(50)
    c.wait(1450)
    c.shoot("end", -1.48, 2.06, 2.19, -174, 25)
    c.shoot("joint", -1.13, 1.95, 2.15, 178, 23)
    c.shoot("spreader", -1.40, 2.13, 2.25, -178, 27)
    c.block(-3, 1, 1, ROPE + "[facing=south,connected=false]")
    c.wait(1100)
    c.check("two_states", f"if block -3 {Y+1} 1 {ROPE}[connected=false] "
            f"if block -2 {Y+1} 0 {ROPE}[connected=true]")
    c.shoot("rigging", -1.33, 1.90, 2.5, 166, 19)
    c.shoot("two-ropes", -1.30, 1.90, 2.2, 164, 22)
    c.shoot("coils", -1.55, 1.86, 2.3, 171, 19)
    c.shoot("two-sides", -1.06, 2.03, 2.38, 157, 22)
    c.shoot("braid", -1.45, 1.85, 2.17, 169, 21)


def samples(c):
    c.cmd("time set 5200", "gamerule block_drops false")
    c.fill(-24, -1, -18, 24, -1, 18, "grass_block")
    c.fill(-10, -1, -6, 10, -1, 6, "dark_oak_planks")
    c.fill(-7, -1, -4, 7, -1, 4, "spruce_planks")
    for side in (-1, 1):
        c.fill(8*side, -1, -4, 8*side, -1, 4, "stripped_spruce_log[axis=z]")
        c.fill(-8, -1, 5*side, 8, -1, 5*side, "stripped_spruce_log[axis=x]")
        c.fill(8*side, 0, -5, 9*side, 0, 5, "spruce_leaves[persistent=true]")
        for z in [-4, 0, 4]:
            c.block(7*side, 0, z, "barrel")
            c.block(7*side, 1, z, "lantern")
        for z in [-3, -1, 1, 3]:
            c.block(7*side, 0, z, "potted_fern")
    for i, color in enumerate(PALETTE):
        x, z = 3*(i%4)-4, 2*(i//4)-3
        c.bag(x, 0, z, color, "east")
        c.check("bag_" + color, f"if block {x} {Y} {z} comforts:sleeping_bag_{color}[part=head,facing=east] "
                f"if block {x-1} {Y} {z} comforts:sleeping_bag_{color}[part=foot,facing=east]")
    c.wait(1200)
    c.shoot("bags", 0.5, 6.6, 0.5, 180, 90)
    c.shoot("bags-close", 0.5, 6.05, 0.5, 180, 90)
    c.shoot("bags-row", 0.5, 6.45, 2.15, 180, 76)
    # A larger rack, with a shared post between each pair of cloths.
    c.fill(-10, 0, -6, 10, 1, 6, "air")
    c.fill(-22, -1, -17, 22, -1, 17, "spruce_planks")
    for side in [-1, 1]:
        c.fill(-14, -1, 6*side, 14, -1, 6*side, "stripped_dark_oak_log[axis=x]")
        c.fill(-18, 0, 7*side, 18, 0, 8*side, "spruce_leaves[persistent=true]")
        c.fill(11*side, -1, -6, 11*side, -1, 6, "stripped_dark_oak_log[axis=z]")
        c.fill(12*side, 0, -6, 13*side, 0, 6, "spruce_leaves[persistent=true]")
        for i in range(-2, 3):
            c.block(12*side, 1, 3*i, "potted_fern")
            c.block(13*side, 1, 3*i, "spruce_leaves[persistent=true]")
    c.fov(30)
    for row in range(4):
        z = 3*row - 5
        c.fill(-10, -1, z, 10, -1, z, "stripped_spruce_log[axis=x]")
        for x in [-10, -5, 0, 5, 10]:
            c.fill(x, 0, z, x, 1, z, "spruce_log")
    for i, color in enumerate(PALETTE):
        x, z = (i%4)*5-8, 3*(i//4)-5
        c.hammock(x, 1, z, color)
        c.check("cloth_" + color, f"if block {x} {Y+1} {z} comforts:hammock_{color}[part=foot,facing=east] "
                f"if block {x+1} {Y+1} {z} comforts:hammock_{color}[part=head,facing=east] "
                f"if block {x-1} {Y+1} {z} {ROPE}[connected=true] if block {x+2} {Y+1} {z} {ROPE}[connected=true]")
    c.check("no_debris", "unless entity @e[type=item]")
    c.shoot("cloths", 0.5, 25.4, 0.0, 180, 90)
    c.shoot("cloths-close", 0.5, 24.0, 0, 180, 90)
    c.shoot("cloths-row", 0.5, 25.1, 6.25, 180, 76)
    c.shoot("cloths-angle", 0.5, 24.7, 10.4, 180, 67)


def sleep(c, a):
    sync(c, a, "connected")
    c.cmd(f"gamemode spectator {A}", "gamerule players_sleeping_percentage 101")
    clearing(c)
    c.fov(50)
    c.cmd("time set 13200", f"gamemode survival {A}", f"tp {A} 0.5 64 4.5 180 45",
          f"effect give {A} saturation infinite 0 true")
    c.wait(2500)
    sync(c, a, "ready")
    a.click([0.5, 64.185, 2.45])
    a.check("sleeping", f"if data entity {A} sleeping_pos")
    sync(c, a, "asleep")
    c.shoot("sleeper", 1.50, 1.90, 4.9, 161, 20)
    c.shoot("sleep-firelight", 1.47, 2.03, 5.05, 161, 22)
    c.shoot("sleep-pine", 1.47, 2.03, 5.05, 161, 22)
    c.shoot("sleep-spruce", 1.50, 1.90, 4.9, 161, 20)
    c.shoot("sleep-over", 1.48, 2.2, 4.85, 161, 25)
    c.shoot("sleep-side", 1.6, 2.4, 5.2, 159, 24)
    c.shoot("sleep-cloth", 1.56, 1.92, 4.76, 160, 20)
    c.cmd(f"damage {A} 1 minecraft:generic")
    c.wait(1100)
    c.check("up", f"unless data entity {A} sleeping_pos")
    c.cmd(f"tp {A} -0.5 64 2.5 180 18")
    c.wait(1200)
    sync(c, a, "ready_again")
    a.click([-0.5, 65.05, 0.53])
    a.check("hanging", f"if data entity {A} sleeping_pos")
    sync(c, a, "asleep_again")
    c.shoot("suspended", 1.48, 2.2, 4.85, 161, 25)
    c.shoot("under", 0.05, 0.61, 2.85, 180, -11)
    # Clear the foreground for the close-up. A lantern beside the
    # hammock keeps the ropes lit without sparks crossing the camera.
    c.cmd("gamerule block_drops false")
    c.block(0, 0, 1, "air")
    c.block(-2, 0, 2, "lantern")
    c.wait(1200)
    c.check("clearing", f"if block 0 {Y} 1 air if block 0 {Y} 2 air unless entity @e[type=item] "
            f"if data entity {A} sleeping_pos")
    c.fov(45)
    c.shoot("across", 0, 2.20, 3.6, 180, 13)
    c.shoot("posts", 0, 2.37, 3.9, 180, 14)
    c.shoot("across-close", 0, 2.05, 3.56, 180, 14)
    c.shoot("repose", 0, 2.08, 3.51, 180, 15)
    c.shoot("between-posts", 0, 2.24, 3.64, 180, 16)
    c.shoot("lift", 0, 2.70, 3.55, 180, 25)
    c.shoot("side-on", -0.42, 2.1, 3.55, -173, 13)
    c.cmd(f"damage {A} 1 minecraft:generic")
    c.wait(900)
    c.check("awake", f"unless data entity {A} sleeping_pos")
    sync(c, a, "finished")
    c.step("disconnect", timeout_ms=65000)  # Leave before the other player disconnects.


SCENES = {"camp": camp, "embers": embers, "samples": samples, "sleep": sleep, "fasteners": fasteners}


def run(args):
    c = Camera(args.width)
    a = Client(A) if args.scene == "sleep" else None
    if a:
        sleep(c, a)
    else:
        SCENES[args.scene](c)
    root = args.out.resolve()
    path = c.write(root / "scenarios")
    if a:
        second = a.write(root / "scenarios")
    scene = dict(slug="comforts", mod="comforts", kind="multiplayer", level="flat", seed=SEED,
                 width=args.width, height=args.width * 9 // 16, player=CAMERA,
                 scenario=json.loads(path.read_text()), peers={A: json.loads(second.read_text())} if a else {})
    (root / "case.json").write_text(json.dumps(scene, indent=2) + "\n")
    if args.generate_only:
        return
    command = ["marrow-fleet", "run", "--hosts", args.hosts, "--marrow-runtime", "0.3.26",
               "--kind", "multiplayer", "--mod", str(args.mod.resolve()), "--level-type", "flat", "--level-seed", str(SEED),
               "--op-clients", "--post-cmd-wait", "1",
               "--mp-width", str(args.width), "--mp-height", str(args.width * 9 // 16),
               "--client", CAMERA + "=" + str(path), "--render", args.render,
               "--out-dir", str(root / args.scene), "--timeout", "480"]
    if (root / args.scene).exists():
        raise FileExistsError(root / args.scene)
    if a:
        command.extend(["--client", A + "=" + str(second)])
    for marker in c.markers + (a.markers if a else []):
        command.extend(["--server-expect-log", "[Server] " + marker])
    for key in SERVER_DENY:
        command.extend(["--server-forbid-log", key])
    if args.registry_build:
        command.append("--registry-build")
    subprocess.run(command, check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hosts")
    ap.add_argument("--mod", type=Path, default=BASE / "mod")
    ap.add_argument("--registry-build", action="store_true", help="Compile an unpacked release in strict registry mode")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--width", type=int, choices=[960, 1280, 1920, 2560], default=2560)
    ap.add_argument("--render", default="auto")
    ap.add_argument("--generate-only", action="store_true")
    ap.add_argument("scene", choices=list(SCENES))
    args = ap.parse_args()
    if not args.hosts and not args.generate_only:
        ap.error("--hosts is required for live runs")
    run(args)
