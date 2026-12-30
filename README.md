# Comforts for Marrow

Take a sleeping bag on the road and keep your bed at home as your respawn point. This is an unofficial port of [Illusive Soulworks’ Comforts 15.0.0+26.1.2](https://www.curseforge.com/minecraft/mc-mods/comforts/files/8298015) for **Minecraft 26.4.1** and **Marrow 0.3.26**.

**Hammocks use regular nighttime sleep here.** The original can skip from day to dusk. Marrow checks the world's sleep rule both when you lie down and while you're asleep. In the normal Overworld a clear daytime attempt leaves the hammock up and the clock alone.

<!-- release-gallery -->
![A red sleeping bag at a spruce camp with a yellow hammock between two trees.](docs/media/camp.png)

[Download 0.1.0](https://github.com/FloorIsGround/marrow-comforts/releases/tag/v0.1.0) · Install on both client and server · [Release checks](release/README.md)

<details>
<summary>More gameplay screenshots</summary>

![A camper asleep in a red sleeping bag beside the fire.](docs/media/sleep.png)

A camper asleep in a red sleeping bag beside the fire.

![A player resting on the yellow hammock at night.](docs/media/hammock.png)

A player resting on the yellow hammock at night.

![All sixteen sleeping bag colors laid out on a spruce floor.](docs/media/bags.png)

All sixteen sleeping bag colors laid out on a spruce floor.

![All sixteen hammock colors hung between rows of posts.](docs/media/cloths.png)

All sixteen hammock colors hung between rows of posts.

![A loose Rope and Nail beside one supporting the yellow hammock.](docs/media/knot.png)

A loose Rope and Nail beside one supporting the yellow hammock.

</details>

<!-- /release-gallery -->

## Making camp

Find everything in the **Comforts** creative tab. Gear stacks to 64. Hold Shift over a bag or cloth for a reminder about respawning.

* **Sleeping bag** · Face two open spaces and use a bag on the ground. It unfolds away from you and tries to put you to sleep. If it's too early or monsters are nearby, the bag stays out. Use it again when it's safe. Waking up or choosing Leave Bed packs it back into your inventory. If your inventory is full, pick up the dropped bag where you slept.
* **Permanent camp** · Sneak while placing a bag. Use it when you're ready to sleep. It stays put when you wake. Break either end to pick it up.
* **Hammock** · Choose two sturdy, facing walls or trunks with **four empty blocks** in a straight line between them. Fit a Rope and Nail to each inside face at the same height. Use cloth on either rope. The two middle spaces fill with cloth, with the pillow at the far end. Use either half to rest. Removing a support releases the cloth and its unsupported rope.

Sleeping uses Minecraft's Leave Bed screen, nearby-monster checks and multiplayer sleep percentage. A second player can't use an occupied bag or hammock. Neither kind of gear sets a spawn point. Use a regular bed to set one.

## Recipes

| Make | Crafting table |
| --- | --- |
| Sleeping bag | Three matching wool blocks in one vertical column |
| Hammock cloth | One wool in the center, sticks above and below it, string on the left and right |
| Two Ropes and Nails | Place four strings and one iron ingot as shown below |
| A different color | Combine one bag or cloth with one dye in any two slots |

The Rope and Nail pattern uses `S` for string, `I` for an iron ingot and `.` for an empty slot.

```text
S S .
S I .
. . S
```

## Using the port

Use Marrow’s pack workflow to install [the mod](mod) on both client and server. Keep the versions in sync. This package has no external mod dependencies. Its ID is `comforts`. The [server options](docs/settings.md) cover automatic use, sleep hours, effects, wear, phantoms, recovery time and recipes.

For a local build from this checkout, use the matching Marrow 0.3.26 SDK and Blood 0.0.26.

```sh
mkdir -p build/layers
marrow pack mod --no-shrink -o build/layers
marrow fuse --compile mod --mc 26.4.1 --release --sandbox --check-sides -o build/comforts.clot
marrow inspect build/comforts.clot --content
```

Keep the source `.marrow` and its companion assets ZIP together. A compiled `.clot` targets the platform it was built for. See [building and testing](docs/verification.md) for editable sources, recompilation from the two layers and reproducible gameplay checks.

### Differences from the reference

* Marrow 0.3.26 has no independent daytime skip or lying-only mode. There are no separate day votes or wake offsets. This port leaves world time, weather, game rules and ordinary beds under Minecraft's control.
* Use plain gear for placement. Renamed items and other stacks with custom components stay in your hand to protect their data. Dyeing uses Minecraft's transmutation recipe so names and custom data survive recoloring.
* Recovery time applies only to this mod's gear. The port doesn't change vanilla bed restrictions, add a cat behavior, provide cross-mod temperature effects or migrate old loader saves.
* A sleeper's head can show slightly below the thin hammock when viewed from underneath. The sheet is one pixel thick. English is the included localization.

## Credits and license

Original Comforts and its artwork are by [Illusive Soulworks](https://github.com/illusivesoulworks/comforts) and contributors. This community project uses 67 unchanged in-game textures under the [upstream grant for code and assets](https://github.com/illusivesoulworks/comforts/blob/7ea9216691580a2c9ee97b722a621ffa2b4c537d/README.md). The Blood code, models, recipes and tests were written independently from player documentation, cleared artwork and [observed behavior](docs/observations.md).

[MIT AND LGPL-3.0-or-later](LICENSE) · [MIT code license](LICENSE-MIT) · [Attribution and changes](NOTICE) · [Original notice](LICENSE-UPSTREAM) · [GPLv3](COPYING) · [LGPLv3](COPYING.LESSER.txt) · [Texture provenance](docs/resources.tsv)

Unofficial and unaffiliated with Illusive Soulworks, Mojang, Microsoft and MarrowMC. Minecraft supplies its own resources at runtime.
