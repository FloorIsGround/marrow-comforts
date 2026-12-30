# Server settings

The server controls these options. If your client provides a Marrow mod menu, open **Comforts (Unofficial)** and choose its configuration screen. Select **Done** to apply edits or **Cancel** to discard them. You can also edit `config/comforts.bcfg` in the game directory with the world stopped. Restart the world after changing recipes. With no file, the defaults below apply.

For a camp where all bags stay in place, where sleeping gives Speed II for twenty seconds, and where there is a five percent chance that a bag wears out, use these settings.

```toml
autoUse = false
sleepingBagEffects = "minecraft:speed;20;2"
sleepingBagBreakChance = 5
```

| Key | Default | Effect |
| --- | --- | --- |
| `autoUse` | `true` | A normal placement tries to sleep and marks the bag to pack up at wake. Sneaking overrides this for one placement. Existing bags keep their placement choice. |
| `sleepingBagUse` | `"NIGHT"` | Limits when players can use a sleeping bag. |
| `hammockUse` | `"DAY_OR_NIGHT"` | Permits a hammock attempt whenever the world would allow it. |
| `sleepingBagBreakChance` | `0` | Whole percent from 0 through 100. Applies to both permanent and portable bags when a noncreative sleeper wakes, including early exit. |
| `sleepingBagBreakChanceLuckMultiplier` | `0.0` | From −1 through 1. Add the player's Luck times this value to the chance, then clamp the result to 0–100 percent. A negative value rewards positive Luck. |
| `sleepingBagEffects` | `""` | Comma-separated effects applied on waking in an intact sleeping bag. Each entry is `effect_id;seconds;level`. |
| `sleepingBagsStopPhantoms` | `true` | Allow a bag to reset the player's time since rest. |
| `hammocksStopPhantoms` | `true` | Allow a hammock to reset the player's time since rest. |
| `restrictSleeping` | `false` | After a successful night skip, require the sleeper to wait before using either kind of Comforts gear again. |
| `restMultiplier` | `2.0` | Divide ticks skipped by this number, between 1 and 20, and round down to whole ticks of recovery. |
| `enableSleepingBagRecipes` | `true` | Craft and dye sleeping bags. |
| `enableHammockRecipes` | `true` | Craft ropes, craft cloth and dye cloth. |

## Hours

Choose `"NONE"`, `"DAY"`, `"NIGHT"` or `"DAY_OR_NIGHT"` for either use setting. The two single-period settings test whether the dimension is bright outside or dark. All settings still obey the host's bed rules and safety checks. `"DAY"` alone cannot enable daytime naps in the Overworld. `"NONE"` leaves placement and retrieval available.

## Wake effects and recovery

For two effects, try `"minecraft:speed;20;2,minecraft:jump_boost;10;1"`. Levels start at 1. The limits are 16 effects, 1–1,000,000 seconds and levels 1–256. A malformed list is ignored. Unknown effect IDs are left to the host. Entries never run commands.

The optional wait uses world age, so changing the clock cannot make a traveler instantly ready for a second night. Skipping 9,000 ticks at the default divisor gives a wait of 4,500 ticks. An interrupted rest does not start a wait. The timer belongs to the sleeper and the world. It does not restrict other players or ordinary beds.
