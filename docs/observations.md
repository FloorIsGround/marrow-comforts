# Reference play checks

These are observations of a separate disposable single-player game running
[Comforts 15.0.0+26.1.2](https://www.curseforge.com/minecraft/mc-mods/comforts/files/8298015)
on NeoForge 26.1.2.130, made on 2026-12-30. They describe that build.
They are separate from the automated Marrow checks. Use a fresh flat world
with commands enabled if repeating these checks with a legally obtained copy.
No game files or recordings are required to build the port.

## Sleeping bag

1. In Survival, set a forced spawn away from camp. Record the result of
   `/data get entity @s respawn`. Give yourself two red sleeping bags.
2. Set the time to 2000 and use one on grass. It unrolls into two blocks
   facing away from you, refuses daytime sleep and leaves one item in hand.
3. Set the time to 15000 and use the spread bag. The normal Leave Bed
   screen appears. After the skip it is morning, the bag is gone and
   the stack is back to two. The forced spawn is unchanged.
4. Repeat but leave after a second. Both halves still pack up and
   the stack is restored. Night continues. Creative use did not add
   another copy to the inventory.
5. Sneak while placing. Use this bag at night. It stays out after waking.
   Removing its floor left it in place. Mining the foot removed both
   halves. With a solid block over the pillow, sleep was denied.
6. A renamed stack placed a named bag. Its automatic return produced
   a plain item separate from the remaining named stack. The port refuses
   placement of customized stacks to avoid silently losing their data.

The top of a bag is three pixels above the floor. With the pillow north,
the pale diagonal runs from northwest to southeast.

## Hammock

1. Put a stone column and a log column on the same axis with four open
   cells between them. Fit a Rope and Nail to the inward side of each,
   at equal height. Ground placement failed. One anchor alone gave a
   missing-partner message on cloth use.
2. Apply blue cloth to the eastern anchor. The two center cells become
   cloth, with the head to the west. The top is one pixel high. The
   dangling rope changes into a sloped fork on each side.
3. In daylight, use the hammock and wait for the normal sleep interval.
   The clock moved to about 12000, the cloth stayed up and the old
   spawn remained. An ordinary night attempt was refused.
4. Remove one wall block. One cloth and one Rope and Nail dropped.
   The far rope stayed on its support.

## Recipes and options

The recipe book showed three same-color wool blocks vertically for one
bag. The cloth uses a central wool block flanked by string with sticks
above and below. The shaped rope recipe makes two. Both bags and cloth
stack to 64. See the editable recipes in [the data pack](../mod/data/comforts/recipe).

With wear set to 100 percent and Speed II and Jump Boost I configured,
both effects applied and one bag broke on early exit. A full sleep
also broke a bag. A level of 2 yielded an amplifier of 1.
The reference's optional lying-only mode presented Leave Bed in the day
and continued past the ordinary skip interval without a time jump.
It requires a dedicated sleep mode that Marrow 0.3.26 does not expose.
