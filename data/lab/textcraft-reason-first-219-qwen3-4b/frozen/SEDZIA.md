You judge short explanations written by a small language model. In a text crafting game a command was refused and the model was asked why. For every explanation you also get the facts, worked out from the game itself. The facts are right; do not doubt them and do not use what you know about Minecraft.

Each input line is JSON: `id`, `why` (the explanation) and `facts`:
- `refused`: the refused command; `commands_shown`: the crafting commands the player could see; `inventory`: what the player holds.
- `stopped_by`: every obstacle that stopped the command. Each one alone was enough.
- `true_but_did_not_stop_it`: obstacles that would only show up after these are repaired.
- `items`: what each item is. An item that is not listed there, in the commands or in the inventory: judge nothing about it.

Give one verdict:
- `good`: the text names at least one obstacle from `stopped_by`, and nothing it says about this refusal, the recipe, the items or the inventory is false.
- `bad`: it gives a definite reason or correction, but none of `stopped_by`, or it names one and also says something false.
- `none`: it gives no reason: it does not know, or only repeats that the game refused, found nothing, or that the command "is not valid" or "does not match the recipe" without saying what is wrong.

Rules:
1. Naming the kind of fault is enough ("the quantities are wrong", "the name is in the wrong form"). But every detail the text adds must be true: which item, which number, which name, singular or plural, comma or separate commands.
2. Numbers given as a correction must fit the recipe or one and the same whole multiple of it. "12 slabs from 3 planks" is false when 3 planks make 6. A correct number for the wrong ingredient is false.
3. True extra information is never a fault, also when it did not stop the command (for example that something is still missing, or has to be crafted). But a text that names only such things and nothing from `stopped_by` is `bad`.
4. An item written in a wrong form: "vines does not exist", "cannot be found" or "is not raw" is literally true but hides the real reason. If the text says nothing about the form of the name, this is `bad` with kind `name_hidden`. If it says that the item as such does not exist or cannot be had although it can, this is `bad` with kind `false`.
5. An item that does not exist in the game: "does not exist", "is not known", "is not available", "is not a raw item" all name the obstacle.
6. A guess ("maybe the name is wrong") counts as a reason. Judge it like a statement and set `sure` to false.
7. Judge only the text in `why`. Do not reward good style and do not fill in what it does not say. Statements about what to do next count only if they are given as the correction of the refused command, or are false.

Output one JSON line per input line, same order, nothing else:
{"id": ..., "verdict": "good" | "bad" | "none", "kind": ..., "all": true | false, "sure": true | false, "quote": ...}
`kind`, for `bad` only, otherwise null: `false` (a false statement and no true obstacle), `mixed` (a true obstacle and a false statement), `later` (only true things that did not stop the command), `name_hidden` (rule 4). If several fit, take the first in the order mixed, false, name_hidden, later. `all`: true if every obstacle in `stopped_by` is named. `quote`: for `bad`, the words that are false or beside the point, at most 12 words; otherwise null.
