# Building and testing Comforts 0.1.0

The package lives in [mod](../mod). The game loads it on both sides. The content builder is [lib.blood](../mod/lib.blood). The behavior and Blood tests live in [src](../mod/src). The models, textures, recipes, tags, loot tables and English strings are plain files under [assets](../mod/assets) and [data](../mod/data).

## Verified on 0.1.0

The candidate passed all 25 Blood tests, with no skips or refusals. Four independent builds produced identical source and assets layers. The two layers together include the editable code, 67 unchanged textures and the original notices. In a separate test, we changed the English name of the red bag and the startup message after unpacking. The rebuilt mod passed all 25 tests. Only the language file and the edited Blood source differed inside the layers.

The simulator ran 1,170,000 steps across two local passes and three platform runs. All 33 blocks were exercised. The final gameplay runs used the same packaged content on Linux and Windows.

The final 65 gameplay jobs passed 3,906 steps and commands with 670 server-side checks. The integrated client column includes the two separate runs with Sit. Each dedicated test spans a restart.

| Platform | Integrated client | Two clients and server | Dedicated server |
| --- | ---: | ---: | ---: |
| Linux, primary | 35 | 10 | 1 |
| Linux, second CPU target | 7 | 1 | 1 |
| Windows | 7 | 2 | 1 |

All three targets passed the long-distance expedition, including the return to a real home bed after death. The slower Linux client exceeded an initial five-second wait while loading the distant campsite. The final scenario allows 20 seconds for each wait response and checks the same number of game ticks on all three targets.

A separate 60-step check opened the real Marrow settings screen three times. Turning off automatic use and choosing Cancel restored the previous setting. Choosing Done instead preserved the edit, and the next bag stayed in place with the player awake. A local test key opened the screen through `Ui.open_mod_config`. This test key is absent from the distribution.

The four gallery runs completed 1,916 steps and 42 server checks. Each of the six gallery images matches its original camera file byte for byte.

## Local build

Use [Marrow 0.3.26](https://github.com/MarrowMC/marrow/releases/tag/v0.3.26), its matching SDK and native library, Blood 0.0.26, Clang with LLD, Bash and Python 3.10 or newer. The generator uses the system xxHash shared library for stable content identifiers. On Linux this library is commonly packaged as `libxxhash0`. If `b3sum` is on PATH, the verifier independently recomputes the package digests.

Run the commands from the checkout root in a shell with the matching tools on PATH. Set `MARROW_SDK` to the SDK directory containing `packages/`, `MARROW_LIB` to the native library file for that runtime, and `BLOOD_CC` to the matching Clang driver if it is outside Blood's default search path.

```sh
marrow --version
blood --version
scratch="$(mktemp -d)"
python3 tools/generate.py --check
tools/blood.sh
python3 tools/verify.py --out "$scratch/candidate"
```

The Blood script uses a temporary workspace and copies only the SDK packages it needs. It runs check, lint and tests. The verifier checks the generated files, original texture and notice hashes, strict wiring, sandbox, model references, animations and Blood compilation. It also runs the Marrow tests, rejecting skipped or refused tests.

The verifier runs `marrow pack --no-shrink` on a clean copy. It checks every archive path and byte against the editable input except for `content.mcnt`, which Marrow generates. It requires exactly one code layer and one assets layer, validates the exported content, then unpacks those two layers into a new directory. The final checks are equivalent to these commands.

```sh
(
cd "$scratch/candidate"
marrow inspect layers/comforts-0.1.0.marrow --content
marrow fuse --compile unpacked --mc 26.4.1 --release --no-export-content \
  --sandbox --check-sides -o replay.clot
marrow inspect replay.clot --content
)
```

The two inspections must agree on all 33 block and 33 item IDs, the single creative tab and three custom state properties. The verifier also checks all 65 recipes, 132 model records, five tags and 110 English strings by count. It rejects unused or missing textures and unexpected class patches. The compiled file is for local testing on a compatible platform. Distribute the source and assets layers together.

### Changing and recompiling the mod

Make edits in the checkout. To change recurring shapes, UVs, recipes, text or names, edit [the generator](../tools/generate.py) and run `python3 tools/generate.py` from the repository root. The 67 texture files are the original editable PNGs. The generator leaves those files alone. The [resource hashes](resources.tsv) identify the unchanged upstream inputs.

Alternatively, unpack the two published layers, both ZIP archives, into a single empty directory. Preserve the file paths and notices. You can edit the Blood code and resource files directly there. In that directory remove the generated `content.mcnt` before recompiling changed definitions. Use a fresh output directory outside the module.

```sh
out="$(mktemp -d)"
marrow check . --blood --sandbox --strict-wiring --check-textures --check-animations
marrow test .
marrow pack . --no-shrink -o "$out/layers"
marrow fuse --compile . --mc 26.4.1 --release --sandbox --check-sides -o "$out/comforts.clot"
marrow inspect "$out/comforts.clot" --content
```

Use `--no-export-content` only when checking an already packed export. A fresh pack includes updated definitions for the next build. Keep the original copyright, terms and attribution with copies, and document further changes and dates.

## Adversarial checks

From the checkout root, reuse the scratch directory from the verifier.

```sh
build="$scratch/candidate"
marrow fuzz --clot "$build/comforts.clot" --dll "$MARROW_LIB" \
  --runs 3000 --steps 180 --seed 151226 --fault-rate 0 --oracle strict \
  --out-repro "$scratch/strict" --json
marrow fuzz --clot "$build/comforts.clot" --dll "$MARROW_LIB" \
  --runs 3000 --steps 180 --seed 151226 --fault-rate 0.1 --oracle no-dupe \
  --out-repro "$scratch/faults" --json
```

On the 0.1.0 candidate, both passes discovered and exercised 33 blocks. Each ran 540,000 steps with no trap or reported violation. The simulator tests cover short writes of zero through four rigging cells, invalid player handles, blocked or unloaded partners, duplicate wake events, rejected overflow drops with a full inventory and invalid client pose data. The fuzzer checks generic block behavior. Actual time skips, item counts, spawn points and sleep screens require the game.

## Gameplay checks

Use disposable worlds. These tests set game rules, move and damage test players, break blocks, restart the test server and, in one case, terminate it after a disk flush. Use only isolated copies. The scripts use the separate `marrow-fleet` test runner with Minecraft 26.4.1 and the Marrow 0.3.26 driver. No driver, game files, profiles or test server are distributed with the mod.

The [client](../tests/client.py), [multiplayer](../tests/multiplayer.py) and [gallery](../tests/gallery.py) scripts accept `--generate-only` without any Fleet connection. This writes the exact player input steps, server commands and assertions under `scenarios/`. The [restart](../tests/restart.py) script lists the two sets of dedicated-server commands directly.

```sh
python3 tests/client.py --out "$scratch/steps" --generate-only no_spawn home_bed rigging
python3 tests/multiplayer.py --out "$scratch/peers" --generate-only contested
```

For live runs set `hosts` to a comma-separated list of your configured Fleet host aliases and `linux_hosts` to the Linux members. Use fresh output paths each time. Use `--registry-build` with the unpacked layers to compile a release for each host with side checks, sandboxing and the packaged content table. For a compatible platform you can pass the exact local build using `--mod "$build/comforts.clot"` and omit `--registry-build`. Configuration files in [tests](../tests) apply only to the corresponding test worlds.

The Windows standalone client runner does not stage `--mod-config`. Run the six single-player cases with presets on Linux. On Windows and Linux, `rest_timer` loads the same preset as `expiry` on the dedicated server. Its two clients use their own default settings. It checks the recovery interval, another player's independent eligibility, phantom counters and spawn preservation.

```sh
python3 tests/restart.py --out "$scratch/dedicated" --registry-build --mod "$build/unpacked" --hosts "$hosts"
python3 tests/client.py --out "$scratch/live" --registry-build --mod "$build/unpacked" --hosts "$hosts" \
  no_spawn travel home_bed travel_real expedition rigging supports storms hazards forced injury steady evicted \
  death recall overflow blast changeover water sweep protection crosswise colors \
  recipes dye_data help_text creative crossing
python3 tests/client.py --out "$scratch/presets" --registry-build --mod "$build/unpacked" --hosts "$linux_hosts" \
  expiry filtered manual options early_exit restricted
for scene in contested mixed_beds rigged racing reconnect recovery flushed poses late_view rest_timer
do
  python3 tests/multiplayer.py --out "$scratch/peers-$scene" --hosts "$hosts" \
    --registry-build --mod "$build/unpacked" "$scene"
done
```

For a second fuzz pass on each configured platform, run the following from the same shell.

```sh
marrow-fleet run --kind fuzz --registry-build --mod "$build/unpacked" --marrow-runtime 0.3.26 \
  --hosts "$hosts" --fuzz-runs 300 --fuzz-steps 100 --fuzz-fault-rate 0.10 \
  --seed 151226 --out-dir "$scratch/platform-fuzz" --timeout 300
```

The optional [Sit interoperability test](../tests/client.py) uses [this version of Sit](https://github.com/FloorIsGround/marrow-sit/tree/f47286549cfec45e36bf103ba7a846f482f85ca8). Set `host` to one Fleet host and `sit` to the Sit checkout. In registry mode both mods need their packaged `content.mcnt` files. Without its export, Sit can initialize without registering the seat entity.

```sh
mkdir -p "$scratch/sit-layers" "$scratch/sit-source"
marrow pack "$sit" --no-shrink -o "$scratch/sit-layers"
python3 -m zipfile -e "$scratch/sit-layers/marrow-sit-0.1.0.marrow" "$scratch/sit-source"
marrow inspect "$scratch/sit-source/content.mcnt" --content
python3 tests/client.py --out "$scratch/compat" --hosts "$host" \
  --registry-build --mod "$build/unpacked" --sit "$scratch/sit-source" sit
```

### What to look for

* **Home and travel.** A bag used after tick 15000 sets the sleeping position, removes one item from the stack and reaches dawn. The player has the original count on waking. Check three independent spawn cases with no spawn, a forced spawn and a regular home bed. In the last case the player must respawn at that bed after dying. One travel test visits the Nether, verifies refusal there, returns to the Overworld and sleeps. A second one changes dimensions during a rest, accounts for both bags and reuses the same site. The expedition test walks away from home and teleports over 6,000 blocks to camp across a chunk boundary. Verify that the home chunk unloads before sleep, that the camper respawns at the original bed on death, and that the campsite stays empty after unloading and reloading. The test uses a world with inventory retention on.
* **Interrupted nights.** Escape, damage, death, removal of either half, replacement with stone and teleports must leave no duplicate gear or active claim. A permanent bag stays placed. With all 36 slots full, the player keeps 2,304 cobblestone and can pick up the single dropped bag. Check offhand placement and confirm that sleeping in Creative never adds an item. Blocking the pillow or adding a nearby hostile mob prevents sleep. The explosion test uses in-game TNT over obsidian with blast drop decay disabled. It accounts for both halves of occupied gear and both ropes.
* **Rigging.** A floor, a lone anchor, a blocked gap or a customized stack must leave the item intact. With both ropes supported, a daytime attempt in clear weather leaves the clock running normally. Ordinary night sleep skips to morning and leaves the hammock up. Cutting a support releases one cloth and one rope, with the other rope still attached. The support stress test hangs eight spans across a chunk boundary in alternating directions. Removing both walls in turn must yield eight cloths and sixteen ropes in total.
* **Weather.** Start a thunderstorm at tick 2000 and hold the sleep vote above 100 percent. The host allows sleep in the storm. Clearing it must end the rest without changing the spawn point or losing a bag. Only the test harness changes weather.
* **Recovery.** Start a wait by sleeping through the night on a hammock. Jump the clock forward and try a bag before the wait expires. Check that normal sleep resumes after the actual elapsed ticks and that each kind of gear follows its own phantom setting.
* **Multiplayer.** Check occupancy from both ends, two people hanging the same span, shared sleep votes, a camper beside a vanilla bed user, and recovery records for distinct players. Check disconnect, rejoin and a full server restart. Compare the four compass directions with a spectator, then join after a camper is already asleep. A deliberately interrupted server can only demonstrate recovery of state actually flushed to disk.
* **Persistence.** The dedicated restart crosses a chunk boundary with each kind of bed, checks three stacks of 64 in a barrel after loading, then requires exactly one drop of each kind.
* **Interactions.** Mounted Sit players stay seated. After dismount, a real sleep succeeds. Test recipe inputs with a powered crafter, including mixed wool rejection, recoloring data, disabled recipes and the two-rope output.

Recheck the retained job folders with the following command. It reads the original player actions, driver and server reports, verifies all steps and marker words, and checks the expected image files, including the PNG chunk checksums.

```sh
python3 tests/evidence.py "$scratch/dedicated" "$scratch/live" "$scratch/presets" "$scratch/peers-contested"
```

An integrated test requires every named server marker and checks for command loss, reentrant hook warnings, asset errors, traps and failed inputs. Multiplayer checks use barriers between distinct clients and require the matching server messages. Use the screenshots as visual checks in addition to the assertions.

### Rendering the gallery

Set `host` to a single host with a graphics device. Each scene uses seed `151226` and builds a temporary set in Minecraft. The scripts write the scene, player inputs and resolution together as `case.json`. The camera is a spectator with the HUD hidden. The sleep scene uses a second player to use the bed and hammock. The camera changes field of view through Options on the temporary client.

```sh
for scene in embers sleep samples fasteners
do
  python3 tests/gallery.py --out "$scratch/gallery-$scene" --hosts "$host" \
    --mod "$build/comforts.clot" --width 2560 "$scene"
done
```

The gallery uses unedited 2560 × 1440 gameplay frames. The camera player is `Explorer`. The second test player is `North`. Both are local test profiles. All four scenes use default mod settings. Campfire particles and other details can vary. The comparison frames from the original implementation are private and are not part of this project.

| Scene | Frame in the camera output | Gallery file |
| --- | --- | --- |
| `embers` | `twilight.png` | [Camp](media/camp.png) |
| `sleep` | `sleep-cloth.png` | [Sleeping bag](media/sleep.png) |
| `sleep` | `repose.png` | [Hammock](media/hammock.png) |
| `samples` | `bags-close.png` | [All bags](media/bags.png) |
| `samples` | `cloths-close.png` | [All cloths](media/cloths.png) |
| `fasteners` | `rigging.png` | [Ropes](media/knot.png) |

## Runtime boundary

The mod requests world read and write for placement, item transfer, sleep, wake and safety checks, HUD for tooltips, and Save for server settings and optional per-player recovery. Render and Net align the sleeping player with the pillow. The server sends a 28-byte position and orientation hint when a player lies down, when an observer begins tracking the sleeper and when the rest ends. A late observer can receive a standing pose. In that case the correction requires the matching bed and an exact resting position within 0.001 block on each axis. A transient model offset leaves the player's camera, movement and hitbox alone. No client message commands a sleep. No auxiliary simulation mod is required.

Minecraft controls sleep permissions, voting and the clock. Marrow’s [sleep API](https://github.com/MarrowMC/marrow/blob/v0.3.26/packages/sdk/services_v2.blood#L10335-L10353) keeps the player’s existing spawn point. It checks the world’s bed rule [before sleep](https://github.com/MarrowMC/marrow/blob/v0.3.26/host/src/mc264/java/com/marrow/mc264/Mc264ServerPolicy.java#L1210-L1219) and [while asleep](https://github.com/MarrowMC/marrow/blob/v0.3.26/host/src/mc264/java/com/marrow/mc264/Mc264ServerPolicy.java#L1151-L1156). A clear Overworld day fails that rule. The mod leaves the clock and weather alone. See [the reference observations](observations.md) and [the differences from the original](../README.md#differences-from-the-reference) before comparing editions.
