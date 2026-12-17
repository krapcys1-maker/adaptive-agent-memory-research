"""TextCraft recipe world: Minecraft crafting recipes -> one recipe per craftable item, raw items, depths.

Source data: the TextCraft recipe set (Minecraft ``recipes/*.json`` and, if present, ``tags/items/*.json``), on the
lab machine. It is NOT copied into the repository; :func:`recipes_digest` pins it (sha256 over every file, path
sorted) and the pool manifest records that digest.

Adapter rules (deterministic, written before any pilot; the README lists them as A1-A4):

- A1 Only ``minecraft:crafting_shaped`` and ``minecraft:crafting_shapeless`` recipes are read. An ingredient given as a
  tag or as a list of alternatives is resolved to the first concrete item in sorted order (a tag via the tag files;
  a tag without known members drops the recipe).
- A2 Item names: namespace removed, ``_`` -> space (``minecraft:oak_planks`` -> ``oak planks``).
- A3 Raw (gettable) items: items that are never the output of a kept recipe. Items whose every recipe needs an item
  that cannot be reached from raw items (cycles such as ingot <-> block <-> nugget) are promoted to raw items one at
  a time, the item used as an ingredient in the most recipes first (ties by name), until every item is reachable.
  Recipes whose output is a raw item are dropped.
- A4 One recipe per craftable item: the one with the smallest depth (depth = 1 + the largest ingredient depth, raw
  items have depth 0), ties by recipe file name. A craft command must use that recipe (any whole multiple of it).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

CRAFTING_TYPES = ("minecraft:crafting_shaped", "minecraft:crafting_shapeless")


def item_name(raw: str) -> str:
    """``minecraft:oak_planks`` -> ``oak planks`` (rule A2)."""
    return raw.split(":", 1)[-1].replace("_", " ").strip()


@dataclass(frozen=True)
class Recipe:
    """One crafting recipe: ``count`` of ``output`` from ``ingredients`` (item, number), sorted by item name."""

    output: str
    count: int
    ingredients: tuple[tuple[str, int], ...]
    source: str = ""

    def __post_init__(self) -> None:
        if self.count < 1 or not self.ingredients or any(n < 1 for _i, n in self.ingredients):
            raise ValueError(f"bad recipe for {self.output!r}")
        object.__setattr__(self, "ingredients", tuple(sorted(self.ingredients)))

    def command(self, times: int = 1) -> str:
        """The crafting command, as the environment shows it and accepts it."""
        parts = ", ".join(f"{n * times} {item}" for item, n in self.ingredients)
        return f"craft {self.count * times} {self.output} using {parts}"


def _resolve(ingredient, tags: Mapping[str, list[str]]) -> str | None:
    options = ingredient if isinstance(ingredient, list) else [ingredient]
    names: list[str] = []
    for opt in options:
        if not isinstance(opt, dict):
            continue
        if "item" in opt:
            names.append(item_name(opt["item"]))
        elif "tag" in opt:
            names.extend(item_name(m) for m in tags.get(item_name(opt["tag"]), []))
    return sorted(names)[0] if names else None


def parse_recipe(data: dict, tags: Mapping[str, list[str]], source: str = "") -> Recipe | None:
    """A Minecraft recipe JSON -> :class:`Recipe`, or ``None`` if it is not a usable crafting recipe (rule A1)."""
    if data.get("type") not in CRAFTING_TYPES:
        return None
    result = data.get("result")
    if not isinstance(result, dict) or "item" not in result:
        return None
    counts: dict[str, int] = {}
    if data["type"] == "minecraft:crafting_shaped":
        key = data.get("key", {})
        for row in data.get("pattern", []):
            for ch in row:
                if ch == " ":
                    continue
                if ch not in key:
                    return None
                name = _resolve(key[ch], tags)
                if name is None:
                    return None
                counts[name] = counts.get(name, 0) + 1
    else:
        for ing in data.get("ingredients", []):
            name = _resolve(ing, tags)
            if name is None:
                return None
            counts[name] = counts.get(name, 0) + 1
    output = item_name(result["item"])
    if not counts or output in counts:
        return None
    return Recipe(output=output, count=int(result.get("count", 1)), ingredients=tuple(counts.items()), source=source)


def _tags_of(root: Path) -> dict[str, list[str]]:
    tags: dict[str, list[str]] = {}
    tag_dir = root / "tags" / "items"
    if not tag_dir.is_dir():
        return tags
    raw: dict[str, list[str]] = {}
    for p in sorted(tag_dir.glob("*.json")):
        raw[item_name(p.stem)] = [v if isinstance(v, str) else v.get("id", "")
                                  for v in json.loads(p.read_text(encoding="utf-8")).get("values", [])]

    def expand(name: str, seen: frozenset) -> list[str]:
        out: list[str] = []
        for v in raw.get(name, []):
            if v.startswith("#"):
                sub = item_name(v[1:])
                if sub not in seen:
                    out.extend(expand(sub, seen | {sub}))
            elif v:
                out.append(v)
        return out

    for name in raw:
        tags[name] = sorted(set(expand(name, frozenset({name}))))
    return tags


def load_recipes(root: str | Path) -> list[Recipe]:
    """Every usable crafting recipe under ``<root>/recipes`` (file name order)."""
    root = Path(root)
    tags = _tags_of(root)
    out = []
    for p in sorted((root / "recipes").glob("*.json")):
        r = parse_recipe(json.loads(p.read_text(encoding="utf-8")), tags, source=p.stem)
        if r is not None:
            out.append(r)
    return out


def recipes_digest(root: str | Path) -> str:
    """sha256 over (relative path, sha256 of the file) of every file under ``recipes/`` and ``tags/``."""
    root = Path(root)
    h = hashlib.sha256()
    for sub in ("recipes", "tags"):
        base = root / sub
        if not base.is_dir():
            continue
        for p in sorted(x for x in base.rglob("*") if x.is_file()):
            rel = p.relative_to(root).as_posix()
            h.update(f"{rel}\0{hashlib.sha256(p.read_bytes()).hexdigest()}\n".encode())
    return h.hexdigest()


class World:
    """The crafting world of one recipe set: raw items, one recipe per craftable item, depths (rules A3, A4)."""

    def __init__(self, recipes: Iterable[Recipe]) -> None:
        all_recipes = sorted(recipes, key=lambda r: (r.output, r.source, r.command()))
        outputs = {r.output for r in all_recipes}
        items = set(outputs) | {i for r in all_recipes for i, _n in r.ingredients}
        use = {}
        for r in all_recipes:
            for i, _n in r.ingredients:
                use[i] = use.get(i, 0) + 1
        raw = items - outputs
        while True:
            depth, chosen = self._depths(all_recipes, raw)
            unresolved = sorted(outputs - raw - set(depth))
            if not unresolved:
                break
            promote = min(unresolved, key=lambda i: (-use.get(i, 0), i))
            raw = raw | {promote}
        self.raw: frozenset[str] = frozenset(raw)
        self.recipes: dict[str, Recipe] = chosen
        self.depth: dict[str, int] = {**{i: 0 for i in raw}, **depth}

    @staticmethod
    def _depths(recipes: list[Recipe], raw: set[str]) -> tuple[dict[str, int], dict[str, Recipe]]:
        depth: dict[str, int] = {}
        chosen: dict[str, Recipe] = {}
        known = {i: 0 for i in raw}
        changed = True
        while changed:  # Bellman-Ford style: depths only decrease, ties only move to a smaller recipe key
            changed = False
            for r in recipes:
                if r.output in raw or not all(i in known for i, _n in r.ingredients):
                    continue
                d = 1 + max(known[i] for i, _n in r.ingredients)
                old = chosen.get(r.output)
                better = (old is None or d < depth[r.output]
                          or (d == depth[r.output] and (r.source, r.command()) < (old.source, old.command())))
                if better:
                    depth[r.output] = d
                    chosen[r.output] = r
                    known[r.output] = d
                    changed = True
        return depth, chosen

    def craftable(self) -> list[str]:
        return sorted(self.recipes)

    def closure(self, target: str) -> frozenset[str]:
        """Every item in the crafting tree of ``target`` (intermediate and raw), without ``target`` itself."""
        out: set[str] = set()
        stack = [target]
        while stack:
            item = stack.pop()
            r = self.recipes.get(item)
            if r is None:
                continue
            for i, _n in r.ingredients:
                if i not in out:
                    out.add(i)
                    stack.append(i)
        out.discard(target)
        return frozenset(out)

    def tree_recipes(self, target: str) -> list[Recipe]:
        """The recipes of ``target`` and of every craftable item in its tree, by depth then name."""
        items = [i for i in self.closure(target) | {target} if i in self.recipes]
        return [self.recipes[i] for i in sorted(items, key=lambda i: (self.depth[i], i))]


def synthetic_recipes() -> list[Recipe]:
    """A small invented recipe set for tests and fake-model dry runs only. Never a measurement input."""
    R = Recipe
    return [
        R("oak planks", 4, (("oak log", 1),), "oak_planks"),
        R("birch planks", 4, (("birch log", 1),), "birch_planks"),
        R("spruce planks", 4, (("spruce log", 1),), "spruce_planks"),
        R("stick", 4, (("oak planks", 2),), "stick"),
        R("oak slab", 6, (("oak planks", 3),), "oak_slab"),
        R("birch slab", 6, (("birch planks", 3),), "birch_slab"),
        R("spruce slab", 6, (("spruce planks", 3),), "spruce_slab"),
        R("oak stairs", 4, (("oak planks", 6),), "oak_stairs"),
        R("birch stairs", 4, (("birch planks", 6),), "birch_stairs"),
        R("spruce stairs", 4, (("spruce planks", 6),), "spruce_stairs"),
        R("oak fence", 3, (("oak planks", 4), ("stick", 2)), "oak_fence"),
        R("birch fence", 3, (("birch planks", 4), ("stick", 2)), "birch_fence"),
        R("oak sign", 3, (("oak planks", 6), ("stick", 1)), "oak_sign"),
        R("birch sign", 3, (("birch planks", 6), ("stick", 1)), "birch_sign"),
        R("spruce sign", 3, (("spruce planks", 6), ("stick", 1)), "spruce_sign"),
        R("torch", 4, (("coal", 1), ("stick", 1)), "torch"),
        R("ladder", 3, (("stick", 7),), "ladder"),
        R("iron block", 1, (("iron ingot", 9),), "iron_block"),
        R("iron ingot", 9, (("iron block", 1),), "iron_ingot_from_iron_block"),
        R("iron nugget", 9, (("iron ingot", 1),), "iron_nugget"),
        R("iron ingot", 1, (("iron nugget", 9),), "iron_ingot_from_nuggets"),
        R("iron bars", 16, (("iron ingot", 6),), "iron_bars"),
        R("bucket", 1, (("iron ingot", 3),), "bucket"),
        R("shears", 1, (("iron ingot", 2),), "shears"),
        R("lantern", 1, (("iron nugget", 8), ("torch", 1)), "lantern"),
        R("gold block", 1, (("gold ingot", 9),), "gold_block"),
        R("gold nugget", 9, (("gold ingot", 1),), "gold_nugget"),
        R("clock", 1, (("gold ingot", 4), ("redstone", 1)), "clock"),
        R("golden carrot", 1, (("carrot", 1), ("gold nugget", 8)), "golden_carrot"),
        R("white wool", 1, (("string", 4),), "white_wool"),
        R("white carpet", 3, (("white wool", 2),), "white_carpet"),
        R("white bed", 1, (("oak planks", 3), ("white wool", 3)), "white_bed"),
        R("paper", 3, (("sugar cane", 3),), "paper"),
        R("book", 1, (("leather", 1), ("paper", 3)), "book"),
        R("bookshelf", 1, (("book", 3), ("oak planks", 6)), "bookshelf"),
        R("sugar", 1, (("sugar cane", 1),), "sugar"),
        R("cake", 1, (("egg", 1), ("milk bucket", 3), ("sugar", 2), ("wheat", 3)), "cake"),
        R("bread", 1, (("wheat", 3),), "bread"),
        R("hay block", 1, (("wheat", 9),), "hay_block"),
        R("stone bricks", 4, (("stone", 4),), "stone_bricks"),
        R("stone brick slab", 6, (("stone bricks", 3),), "stone_brick_slab"),
        R("stone brick stairs", 4, (("stone bricks", 6),), "stone_brick_stairs"),
        R("stone brick wall", 6, (("stone bricks", 6),), "stone_brick_wall"),
        R("chiseled stone bricks", 1, (("stone brick slab", 2),), "chiseled_stone_bricks"),
        R("snow block", 1, (("snowball", 4),), "snow_block"),
        R("snow", 6, (("snow block", 3),), "snow"),
        R("dried kelp block", 1, (("dried kelp", 9),), "dried_kelp_block"),
        R("bone meal", 3, (("bone", 1),), "bone_meal"),
        R("bone block", 1, (("bone meal", 9),), "bone_block"),
        R("white dye", 1, (("bone meal", 1),), "white_dye"),
    ]
