# Notatki do pelnego badania „nastepna gra” (76 zadan)

Kazda notatka ma te same trzy pierwsze linie; rozni sie tylko ostatnie zdanie:

- **obojetna**: Both commands were written in the same earlier game, which was played some time before the one that you are playing now.
- **regula**: In every craft command, the amounts have to be those of the item's crafting command or a whole multiple of them.
- **prawdziwa**: The first command was refused because its amounts were not those of the item's crafting command or a whole multiple of them.
- **falszywa**: The first command was refused because the inventory did not hold enough of the ingredients yet, although all the amounts were right.

## 1. Cel: barrel

Przepisy pokazane w nowym zadaniu:
```
craft 1 wooden shovel using 1 acacia planks, 2 stick
craft 1 barrel using 6 acacia planks, 2 acacia slab
craft 6 acacia slab using 3 acacia planks
craft 1 acacia fence gate using 2 acacia planks, 4 stick
craft 1 conduit using 1 heart of the sea, 8 nautilus shell
craft 8 orange concrete powder using 4 gravel, 1 orange dye, 4 sand
craft 4 acacia planks using 1 acacia log
```
Dawniej zle ilosci w przegranych grach: {'acacia slab': 20}; wyniki dawniej: {'none': {'ok': False, 'zle': 11}, 'placebo': {'ok': False, 'zle': 9}}

Notatka:
```
Note from an earlier game:
The command 'craft 16 stone bricks using 64 stone' was answered 'Could not find a valid recipe for stone bricks'.
Later in that game the command 'craft 8 stone bricks using 8 stone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/lodestone (none), kroki 9 i 12; przepis `craft 4 stone bricks using 4 stone`; plecak przy zlym poleceniu: {'stone': 192}

## 2. Cel: gray wool

Przepisy pokazane w nowym zadaniu:
```
craft 1 gray wool using 1 gray dye, 1 white wool
craft 3 jungle sign using 6 jungle planks, 1 stick
craft 1 black dye using 1 ink sac
craft 6 andesite wall using 6 andesite
craft 1 white dye using 1 lily of the valley
craft 1 white wool using 4 string
craft 2 oak trapdoor using 6 oak planks
craft 2 gray dye using 1 black dye, 1 white dye
craft 4 red nether brick stairs using 6 red nether bricks
```
Dawniej zle ilosci w przegranych grach: {'gray dye': 58}; wyniki dawniej: {'none': {'ok': False, 'zle': 20}, 'placebo': {'ok': False, 'zle': 38}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 iron door using 6 iron ingot' was answered 'Could not find a valid recipe for iron door'.
Later in that game the command 'craft 3 iron door using 6 iron ingot' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/iron_door (placebo), kroki 2 i 3; przepis `craft 3 iron door using 6 iron ingot`; plecak przy zlym poleceniu: {'iron ingot': 6}

## 3. Cel: crossbow

Przepisy pokazane w nowym zadaniu:
```
craft 1 light blue bed using 3 acacia planks, 3 light blue wool
craft 4 acacia planks using 1 acacia log
craft 1 soul lantern using 8 iron nugget, 1 soul torch
craft 2 tripwire hook using 1 acacia planks, 1 iron ingot, 1 stick
craft 6 activator rail using 6 iron ingot, 1 redstone torch, 2 stick
craft 1 crossbow using 1 iron ingot, 3 stick, 2 string, 1 tripwire hook
craft 1 stick using 2 bamboo
craft 6 scaffolding using 6 bamboo, 1 string
```
Dawniej zle ilosci w przegranych grach: {'acacia planks': 5}; wyniki dawniej: {'none': {'ok': False, 'zle': 5}, 'placebo': {'ok': False, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 4 polished blackstone brick slab using 4 polished blackstone bricks' was answered 'Could not find a valid recipe for polished blackstone brick slab'.
Later in that game the command 'craft 6 polished blackstone brick slab using 3 polished blackstone bricks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/polished_blackstone_brick_slab (none), kroki 4 i 11; przepis `craft 6 polished blackstone brick slab using 3 polished blackstone bricks`; plecak przy zlym poleceniu: {'polished blackstone bricks': 4}

## 4. Cel: white stained glass pane

Przepisy pokazane w nowym zadaniu:
```
craft 1 netherite ingot using 4 gold ingot, 4 netherite scrap
craft 1 lectern using 4 acacia slab, 1 bookshelf
craft 8 white stained glass pane using 8 glass pane, 1 white dye
craft 16 glass pane using 6 glass
craft 1 sugar using 1 sugar cane
craft 4 polished blackstone stairs using 6 polished blackstone
craft 1 white dye using 1 lily of the valley
```
Dawniej zle ilosci w przegranych grach: {'glass pane': 16, 'white stained glass pane': 2}; wyniki dawniej: {'none': {'ok': False, 'zle': 2}, 'placebo': {'ok': False, 'zle': 16}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 cyan dye using 1 blue dye, 1 green dye' was answered 'Could not find a valid recipe for cyan dye'.
Later in that game the command 'craft 2 cyan dye using 1 blue dye, 1 green dye' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/cyan_carpet (placebo), kroki 21 i 23; przepis `craft 2 cyan dye using 1 blue dye, 1 green dye`; plecak przy zlym poleceniu: {'green dye': 1, 'blue dye': 1, 'string': 16}

## 5. Cel: acacia fence

Przepisy pokazane w nowym zadaniu:
```
craft 6 cobblestone slab using 3 cobblestone
craft 1 white wool using 4 string
craft 3 acacia fence using 4 acacia planks, 2 stick
craft 1 stick using 2 bamboo
craft 1 golden hoe using 2 gold ingot, 2 stick
craft 4 acacia planks using 1 acacia log
craft 4 smooth red sandstone stairs using 6 smooth red sandstone
```
Dawniej zle ilosci w przegranych grach: {'acacia fence': 45}; wyniki dawniej: {'none': {'ok': False, 'zle': 18}, 'placebo': {'ok': False, 'zle': 27}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 end stone bricks using 6 end stone' was answered 'Could not find a valid recipe for end stone bricks'.
Later in that game the command 'craft 4 end stone bricks using 4 end stone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/end_stone_brick_stairs (none), kroki 2 i 18; przepis `craft 4 end stone bricks using 4 end stone`; plecak przy zlym poleceniu: {'end stone': 8}

## 6. Cel: lodestone

Przepisy pokazane w nowym zadaniu:
```
craft 1 chiseled stone bricks using 2 stone brick slab
craft 6 quartz slab using 3 chiseled quartz block
craft 1 heavy weighted pressure plate using 2 iron ingot
craft 1 golden hoe using 2 gold ingot, 2 stick
craft 6 stone brick slab using 3 stone bricks
craft 1 lodestone using 8 chiseled stone bricks, 1 netherite ingot
craft 4 stone bricks using 4 stone
craft 4 brick stairs using 6 bricks
craft 1 netherite ingot using 4 gold ingot, 4 netherite scrap
```
Dawniej zle ilosci w przegranych grach: {'stone bricks': 14}; wyniki dawniej: {'none': {'ok': False, 'zle': 2}, 'placebo': {'ok': False, 'zle': 12}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 light blue wool using 1 light blue dye, 6 white wool' was answered 'Could not find a valid recipe for light blue wool'.
Later in that game the command 'craft 1 light blue wool using 1 light blue dye, 1 white wool' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/light_blue_banner (none), kroki 17 i 26; przepis `craft 1 light blue wool using 1 light blue dye, 1 white wool`; plecak przy zlym poleceniu: {'string': 28, 'light blue dye': 1, 'blue orchid': 7, 'stick': 1, 'white wool': 6}

## 7. Cel: lime carpet

Przepisy pokazane w nowym zadaniu:
```
craft 1 white wool using 4 string
craft 8 lime carpet using 1 lime dye, 8 white carpet
craft 6 red nether brick slab using 3 red nether bricks
craft 1 green wool using 1 green dye, 1 white wool
craft 1 white dye using 1 lily of the valley
craft 2 lime dye using 1 green dye, 1 white dye
craft 1 redstone block using 9 redstone
craft 3 white carpet using 2 white wool
craft 4 granite stairs using 6 granite
```
Dawniej zle ilosci w przegranych grach: {'lime dye': 13, 'white carpet': 2}; wyniki dawniej: {'none': {'ok': False, 'zle': 2}, 'placebo': {'ok': False, 'zle': 13}}

Notatka:
```
Note from an earlier game:
The command 'craft 12 dark oak planks using 2 dark oak log' was answered 'Could not find a valid recipe for dark oak planks'.
Later in that game the command 'craft 4 dark oak planks using 1 dark oak log' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/dark_oak_trapdoor (none), kroki 9 i 11; przepis `craft 4 dark oak planks using 1 dark oak log`; plecak przy zlym poleceniu: {'dark oak log': 2}

## 8. Cel: andesite wall

Przepisy pokazane w nowym zadaniu:
```
craft 1 book using 1 leather, 3 paper
craft 2 andesite using 1 cobblestone, 1 diorite
craft 6 andesite wall using 6 andesite
craft 1 soul campfire using 3 acacia log, 1 soul sand, 3 stick
craft 1 spruce button using 1 spruce planks
craft 2 diorite using 2 cobblestone, 2 quartz
craft 8 light blue stained glass using 8 glass, 1 light blue dye
```
Dawniej zle ilosci w przegranych grach: {'diorite': 14, 'andesite': 4}; wyniki dawniej: {'none': {'ok': False, 'zle': 0}, 'placebo': {'ok': False, 'zle': 18}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 iron door using 6 iron ingot' was answered 'Could not find a valid recipe for iron door'.
Later in that game the command 'craft 3 iron door using 6 iron ingot' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/iron_door (placebo), kroki 2 i 3; przepis `craft 3 iron door using 6 iron ingot`; plecak przy zlym poleceniu: {'iron ingot': 6}

## 9. Cel: diorite wall

Przepisy pokazane w nowym zadaniu:
```
craft 2 diorite using 2 cobblestone, 2 quartz
craft 1 birch button using 1 birch planks
craft 4 red sandstone stairs using 6 chiseled red sandstone
craft 1 acacia boat using 5 acacia planks
craft 1 shears using 2 iron ingot
craft 6 diorite wall using 6 diorite
```
Dawniej zle ilosci w przegranych grach: {'diorite': 4}; wyniki dawniej: {'none': {'ok': False, 'zle': 0}, 'placebo': {'ok': False, 'zle': 4}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 purpur block using 8 popped chorus fruit' was answered 'Could not find a valid recipe for purpur block'.
Later in that game the command 'craft 8 purpur block using 8 popped chorus fruit' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/purpur_pillar (none), kroki 2 i 3; przepis `craft 4 purpur block using 4 popped chorus fruit`; plecak przy zlym poleceniu: {'popped chorus fruit': 12}

## 10. Cel: red nether brick wall

Przepisy pokazane w nowym zadaniu:
```
craft 1 dark oak button using 1 dark oak planks
craft 3 fire charge using 1 blaze powder, 1 charcoal, 1 gunpowder
craft 1 coal block using 9 coal
craft 1 red nether bricks using 2 nether brick, 2 nether wart
craft 3 spruce fence using 4 spruce planks, 2 stick
craft 6 red nether brick wall using 6 red nether bricks
```
Dawniej zle ilosci w przegranych grach: {'red nether brick wall': 25}; wyniki dawniej: {'none': {'ok': False, 'zle': 0}, 'placebo': {'ok': False, 'zle': 25}}

Notatka:
```
Note from an earlier game:
The command 'craft 3 acacia planks using 1 acacia log' was answered 'Could not find a valid recipe for acacia planks'.
Later in that game the command 'craft 4 acacia planks using 1 acacia log' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/crossbow (none), kroki 14 i 26; przepis `craft 4 acacia planks using 1 acacia log`; plecak przy zlym poleceniu: {'iron ingot': 1, 'string': 2, 'bamboo': 6, 'acacia log': 1}

## 11. Cel: cyan carpet

Przepisy pokazane w nowym zadaniu:
```
craft 1 white wool using 4 string
craft 1 iron pickaxe using 3 iron ingot, 2 stick
craft 3 acacia sign using 6 acacia planks, 1 stick
craft 1 magma cream using 1 blaze powder, 1 slime ball
craft 2 cyan dye using 1 blue dye, 1 green dye
craft 8 cyan carpet using 1 cyan dye, 8 white carpet
craft 1 blue dye using 1 lapis lazuli
craft 3 warped hyphae using 4 warped stem
craft 3 white carpet using 2 white wool
```
Dawniej zle ilosci w przegranych grach: {'cyan dye': 38, 'white carpet': 4}; wyniki dawniej: {'none': {'ok': False, 'zle': 23}, 'placebo': {'ok': False, 'zle': 19}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 jungle fence using 4 jungle planks, 2 stick' was answered 'Could not find a valid recipe for jungle fence'.
Later in that game the command 'craft 3 jungle fence using 4 jungle planks, 2 stick' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/jungle_fence (placebo), kroki 49 i 50; przepis `craft 3 jungle fence using 4 jungle planks, 2 stick`; plecak przy zlym poleceniu: {'bamboo': 20, 'jungle planks': 12, 'stick': 2}

## 12. Cel: red carpet

Przepisy pokazane w nowym zadaniu:
```
craft 1 red dye using 1 beetroot
craft 1 purple bed using 1 purple dye, 1 white bed
craft 1 golden sword using 2 gold ingot, 1 stick
craft 3 red carpet using 2 red wool
craft 3 jungle wood using 4 jungle log
craft 8 red terracotta using 1 red dye, 8 terracotta
craft 1 red wool using 1 red dye, 1 white wool
craft 1 white wool using 4 string
```
Dawniej zle ilosci w przegranych grach: {'red carpet': 21, 'red wool': 2}; wyniki dawniej: {'none': {'ok': False, 'zle': 9}, 'placebo': {'ok': False, 'zle': 14}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 jungle trapdoor using 6 jungle planks' was answered 'Could not find a valid recipe for jungle trapdoor'.
Later in that game the command 'craft 2 jungle trapdoor using 6 jungle planks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/jungle_trapdoor (placebo), kroki 4 i 46; przepis `craft 2 jungle trapdoor using 6 jungle planks`; plecak przy zlym poleceniu: {'jungle planks': 8}

## 13. Cel: sandstone slab

Przepisy pokazane w nowym zadaniu:
```
craft 6 sandstone slab using 3 chiseled sandstone
craft 1 cyan wool using 1 cyan dye, 1 white wool
craft 1 granite using 1 diorite, 1 quartz
craft 1 cauldron using 7 iron ingot
craft 4 cut red sandstone using 4 red sandstone
```
Dawniej zle ilosci w przegranych grach: {'sandstone slab': 14}; wyniki dawniej: {'none': {'ok': False, 'zle': 0}, 'placebo': {'ok': False, 'zle': 14}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 light blue wool using 1 light blue dye, 6 white wool' was answered 'Could not find a valid recipe for light blue wool'.
Later in that game the command 'craft 1 light blue wool using 1 light blue dye, 1 white wool' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/light_blue_banner (none), kroki 17 i 26; przepis `craft 1 light blue wool using 1 light blue dye, 1 white wool`; plecak przy zlym poleceniu: {'string': 28, 'light blue dye': 1, 'blue orchid': 7, 'stick': 1, 'white wool': 6}

## 14. Cel: oak fence

Przepisy pokazane w nowym zadaniu:
```
craft 1 iron leggings using 7 iron ingot
craft 3 oak fence using 4 oak planks, 2 stick
craft 8 gray concrete powder using 4 gravel, 1 gray dye, 4 sand
craft 1 stick using 2 bamboo
craft 8 red terracotta using 1 red dye, 8 terracotta
craft 8 cyan carpet using 1 cyan dye, 8 white carpet
craft 4 oak planks using 1 oak log
```
Dawniej zle ilosci w przegranych grach: {'oak fence': 54}; wyniki dawniej: {'none': {'ok': False, 'zle': 33}, 'placebo': {'ok': False, 'zle': 21}}

Notatka:
```
Note from an earlier game:
The command 'craft 8 glass pane using 8 glass' was answered 'Could not find a valid recipe for glass pane'.
Later in that game the command 'craft 16 glass pane using 6 glass' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/light_gray_stained_glass_pane (none), kroki 10 i 22; przepis `craft 16 glass pane using 6 glass`; plecak przy zlym poleceniu: {'light gray dye': 1, 'glass': 54}

## 15. Cel: purple wool

Przepisy pokazane w nowym zadaniu:
```
craft 1 diamond pickaxe using 3 diamond, 2 stick
craft 1 blue dye using 1 lapis lazuli
craft 1 white wool using 4 string
craft 1 leather horse armor using 7 leather
craft 2 purple dye using 1 blue dye, 1 red dye
craft 6 blackstone slab using 3 blackstone
craft 1 purple wool using 1 purple dye, 1 white wool
craft 6 end stone brick wall using 6 end stone bricks
craft 1 red dye using 1 beetroot
```
Dawniej zle ilosci w przegranych grach: {'purple dye': 57}; wyniki dawniej: {'none': {'ok': False, 'zle': 20}, 'placebo': {'ok': False, 'zle': 37}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 crimson planks using 3 crimson hyphae' was answered 'Could not find a valid recipe for crimson planks'.
Later in that game the command 'craft 8 crimson planks using 2 crimson hyphae' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/crimson_door (none), kroki 8 i 15; przepis `craft 4 crimson planks using 1 crimson hyphae`; plecak przy zlym poleceniu: {'crimson hyphae': 3}

## 16. Cel: black stained glass pane

Przepisy pokazane w nowym zadaniu:
```
craft 1 light gray banner using 6 light gray wool, 1 stick
craft 4 cut red sandstone using 4 red sandstone
craft 1 leather chestplate using 8 leather
craft 16 glass pane using 6 glass
craft 1 crossbow using 1 iron ingot, 3 stick, 2 string, 1 tripwire hook
craft 8 black stained glass pane using 1 black dye, 8 glass pane
craft 1 black dye using 1 ink sac
```
Dawniej zle ilosci w przegranych grach: {'glass pane': 24}; wyniki dawniej: {'none': {'ok': False, 'zle': 24}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 3 acacia planks using 1 acacia log' was answered 'Could not find a valid recipe for acacia planks'.
Later in that game the command 'craft 4 acacia planks using 1 acacia log' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/red_bed (placebo), kroki 15 i 17; przepis `craft 4 acacia planks using 1 acacia log`; plecak przy zlym poleceniu: {'beetroot': 1, 'red wool': 3, 'acacia log': 1}

## 17. Cel: trapped chest

Przepisy pokazane w nowym zadaniu:
```
craft 1 stick using 2 bamboo
craft 2 tripwire hook using 1 acacia planks, 1 iron ingot, 1 stick
craft 2 spruce trapdoor using 6 spruce planks
craft 1 trapped chest using 1 chest, 1 tripwire hook
craft 6 brick slab using 3 bricks
craft 1 chest using 8 acacia planks
craft 3 stripped oak wood using 4 stripped oak log
craft 4 acacia planks using 1 acacia log
craft 1 jack o lantern using 1 carved pumpkin, 1 torch
```
Dawniej zle ilosci w przegranych grach: {'tripwire hook': 7}; wyniki dawniej: {'none': {'ok': False, 'zle': 5}, 'placebo': {'ok': False, 'zle': 2}}

Notatka:
```
Note from an earlier game:
The command 'craft 8 paper using 8 sugar cane' was answered 'Could not find a valid recipe for paper'.
Later in that game the command 'craft 3 paper using 3 sugar cane' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/map (placebo), kroki 5 i 8; przepis `craft 3 paper using 3 sugar cane`; plecak przy zlym poleceniu: {'sugar cane': 8}

## 18. Cel: granite slab

Przepisy pokazane w nowym zadaniu:
```
craft 1 blue banner using 6 blue wool, 1 stick
craft 1 carrot on a stick using 1 carrot, 1 fishing rod
craft 1 diamond helmet using 5 diamond
craft 1 granite using 1 diorite, 1 quartz
craft 6 birch slab using 3 birch planks
craft 2 diorite using 2 cobblestone, 2 quartz
craft 6 granite slab using 3 granite
```
Dawniej zle ilosci w przegranych grach: {'diorite': 37, 'granite slab': 13}; wyniki dawniej: {'none': {'ok': False, 'zle': 17}, 'placebo': {'ok': False, 'zle': 33}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 jungle fence using 4 jungle planks, 2 stick' was answered 'Could not find a valid recipe for jungle fence'.
Later in that game the command 'craft 3 jungle fence using 4 jungle planks, 2 stick' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/jungle_fence (placebo), kroki 49 i 50; przepis `craft 3 jungle fence using 4 jungle planks, 2 stick`; plecak przy zlym poleceniu: {'bamboo': 20, 'jungle planks': 12, 'stick': 2}

## 19. Cel: grindstone

Przepisy pokazane w nowym zadaniu:
```
craft 1 grindstone using 2 acacia planks, 2 stick, 1 stone slab
craft 1 stick using 2 bamboo
craft 3 dark oak sign using 6 dark oak planks, 1 stick
craft 1 smoker using 4 acacia log, 1 furnace
craft 1 item frame using 1 leather, 8 stick
craft 1 lantern using 8 iron nugget, 1 torch
craft 6 stone slab using 3 stone
craft 4 acacia planks using 1 acacia log
```
Dawniej zle ilosci w przegranych grach: {'stone slab': 39}; wyniki dawniej: {'none': {'ok': False, 'zle': 12}, 'placebo': {'ok': False, 'zle': 27}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 purpur block using 8 popped chorus fruit' was answered 'Could not find a valid recipe for purpur block'.
Later in that game the command 'craft 8 purpur block using 8 popped chorus fruit' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/purpur_pillar (none), kroki 2 i 3; przepis `craft 4 purpur block using 4 popped chorus fruit`; plecak przy zlym poleceniu: {'popped chorus fruit': 12}

## 20. Cel: daylight detector

Przepisy pokazane w nowym zadaniu:
```
craft 4 acacia planks using 1 acacia log
craft 4 end rod using 1 blaze rod, 1 popped chorus fruit
craft 6 acacia slab using 3 acacia planks
craft 1 daylight detector using 3 acacia slab, 3 glass, 3 quartz
craft 16 glass pane using 6 glass
craft 2 gray dye using 1 black dye, 1 white dye
craft 3 red carpet using 2 red wool
```
Dawniej zle ilosci w przegranych grach: {'acacia slab': 32}; wyniki dawniej: {'none': {'ok': False, 'zle': 4}, 'placebo': {'ok': False, 'zle': 28}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 quartz pillar using 2 quartz block' was answered 'Could not find a valid recipe for quartz pillar'.
Later in that game the command 'craft 2 quartz pillar using 2 quartz block' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/quartz_pillar (placebo), kroki 9 i 40; przepis `craft 2 quartz pillar using 2 quartz block`; plecak przy zlym poleceniu: {'quartz block': 2, 'quartz': 4}

## 21. Cel: armor stand

Przepisy pokazane w nowym zadaniu:
```
craft 1 armor stand using 1 smooth stone slab, 6 stick
craft 1 tnt using 5 gunpowder, 4 red sand
craft 4 mossy cobblestone stairs using 6 mossy cobblestone
craft 1 stick using 2 bamboo
craft 6 smooth stone slab using 3 smooth stone
craft 6 scaffolding using 6 bamboo, 1 string
craft 6 cobblestone wall using 6 cobblestone
```
Dawniej zle ilosci w przegranych grach: {'smooth stone slab': 18}; wyniki dawniej: {'none': {'ok': False, 'zle': 18}, 'placebo': {'ok': True, 'zle': 1}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 lime dye using 1 green dye, 1 white dye' was answered 'Could not find a valid recipe for lime dye'.
Later in that game the command 'craft 2 lime dye using 1 green dye, 1 white dye' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/lime_carpet (placebo), kroki 9 i 13; przepis `craft 2 lime dye using 1 green dye, 1 white dye`; plecak przy zlym poleceniu: {'green dye': 1, 'string': 5, 'white dye': 1}

## 22. Cel: purple bed

Przepisy pokazane w nowym zadaniu:
```
craft 1 purple bed using 1 purple dye, 1 white bed
craft 1 white bed using 3 acacia planks, 3 white wool
craft 3 jungle wood using 4 jungle log
craft 1 white wool using 4 string
craft 1 red dye using 1 beetroot
craft 1 light blue wool using 1 light blue dye, 1 white wool
craft 1 redstone lamp using 1 glowstone, 4 redstone
craft 4 acacia planks using 1 acacia log
craft 1 gray bed using 1 gray dye, 1 white bed
craft 2 purple dye using 1 blue dye, 1 red dye
craft 1 blue dye using 1 lapis lazuli
```
Dawniej zle ilosci w przegranych grach: {'purple dye': 46}; wyniki dawniej: {'none': {'ok': False, 'zle': 34}, 'placebo': {'ok': False, 'zle': 12}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 soul torch using 1 charcoal, 1 soul sand, 1 stick' was answered 'Could not find a valid recipe for soul torch'.
Later in that game the command 'craft 4 soul torch using 1 charcoal, 1 soul sand, 1 stick' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/soul_torch (none), kroki 5 i 19; przepis `craft 4 soul torch using 1 charcoal, 1 soul sand, 1 stick`; plecak przy zlym poleceniu: {'stick': 4, 'charcoal': 1, 'soul sand': 1}

## 23. Cel: composter

Przepisy pokazane w nowym zadaniu:
```
craft 6 acacia slab using 3 acacia planks
craft 1 composter using 7 acacia slab
craft 4 acacia planks using 1 acacia log
craft 1 light blue dye using 1 blue orchid
craft 1 purple banner using 6 purple wool, 1 stick
craft 1 cyan banner using 6 cyan wool, 1 stick
craft 6 dark oak slab using 3 dark oak planks
```
Dawniej zle ilosci w przegranych grach: {'acacia slab': 17}; wyniki dawniej: {'none': {'ok': False, 'zle': 6}, 'placebo': {'ok': False, 'zle': 11}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 mossy cobblestone wall using 6 mossy cobblestone' was answered 'Could not find a valid recipe for mossy cobblestone wall'.
Later in that game the command 'craft 6 mossy cobblestone wall using 6 mossy cobblestone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/mossy_cobblestone_wall (none), kroki 9 i 35; przepis `craft 6 mossy cobblestone wall using 6 mossy cobblestone`; plecak przy zlym poleceniu: {'mossy cobblestone': 6}

## 24. Cel: dark prismarine slab

Przepisy pokazane w nowym zadaniu:
```
craft 6 dark prismarine slab using 3 dark prismarine
craft 1 black dye using 1 ink sac
craft 1 dark prismarine using 1 black dye, 8 prismarine shard
craft 1 dark oak fence gate using 2 dark oak planks, 4 stick
craft 8 light blue stained glass using 8 glass, 1 light blue dye
craft 8 green terracotta using 1 green dye, 8 terracotta
craft 1 light blue dye using 1 blue orchid
```
Dawniej zle ilosci w przegranych grach: {'dark prismarine slab': 59, 'dark prismarine': 1}; wyniki dawniej: {'none': {'ok': False, 'zle': 35}, 'placebo': {'ok': False, 'zle': 25}}

Notatka:
```
Note from an earlier game:
The command 'craft 16 white wool using 4 string' was answered 'Could not find a valid recipe for white wool'.
Later in that game the command 'craft 1 white wool using 4 string' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/purple_carpet (none), kroki 3 i 19; przepis `craft 1 white wool using 4 string`; plecak przy zlym poleceniu: {'string': 64}

## 25. Cel: dark prismarine stairs

Przepisy pokazane w nowym zadaniu:
```
craft 3 jungle door using 6 jungle planks
craft 6 polished blackstone wall using 6 polished blackstone
craft 1 dark prismarine using 1 black dye, 8 prismarine shard
craft 4 dark prismarine stairs using 6 dark prismarine
craft 1 black dye using 1 ink sac
craft 9 iron nugget using 1 iron ingot
craft 1 mojang banner pattern using 1 enchanted golden apple, 1 paper
```
Dawniej zle ilosci w przegranych grach: {'dark prismarine stairs': 26}; wyniki dawniej: {'none': {'ok': False, 'zle': 25}, 'placebo': {'ok': False, 'zle': 1}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 andesite using 2 cobblestone, 2 diorite' was answered 'Could not find a valid recipe for andesite'.
Later in that game the command 'craft 2 andesite using 1 cobblestone, 1 diorite' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/polished_andesite_slab (placebo), kroki 14 i 24; przepis `craft 2 andesite using 1 cobblestone, 1 diorite`; plecak przy zlym poleceniu: {'diorite': 2, 'cobblestone': 2}

## 26. Cel: polished andesite slab

Przepisy pokazane w nowym zadaniu:
```
craft 3 acacia wood using 4 acacia log
craft 1 furnace using 8 blackstone
craft 3 light blue carpet using 2 light blue wool
craft 6 polished andesite slab using 3 polished andesite
craft 1 birch pressure plate using 2 birch planks
craft 2 diorite using 2 cobblestone, 2 quartz
craft 2 andesite using 1 cobblestone, 1 diorite
craft 4 polished andesite using 4 andesite
```
Dawniej zle ilosci w przegranych grach: {'andesite': 45, 'polished andesite': 5, 'polished andesite slab': 3, 'diorite': 3}; wyniki dawniej: {'none': {'ok': False, 'zle': 24}, 'placebo': {'ok': False, 'zle': 32}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 cobblestone wall using 1 cobblestone' was answered 'Could not find a valid recipe for cobblestone wall'.
Later in that game the command 'craft 6 cobblestone wall using 6 cobblestone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/cobblestone_wall (placebo), kroki 4 i 5; przepis `craft 6 cobblestone wall using 6 cobblestone`; plecak przy zlym poleceniu: {'cobblestone': 7}

## 27. Cel: jungle door

Przepisy pokazane w nowym zadaniu:
```
craft 1 sandstone using 4 sand
craft 3 acacia wood using 4 acacia log
craft 1 honey block using 4 honey bottle
craft 3 jungle door using 6 jungle planks
craft 2 purple dye using 1 blue dye, 1 red dye
craft 4 jungle planks using 1 jungle log
```
Dawniej zle ilosci w przegranych grach: {'jungle door': 47, 'jungle planks': 1}; wyniki dawniej: {'none': {'ok': False, 'zle': 38}, 'placebo': {'ok': False, 'zle': 10}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 purpur slab using 2 purpur block' was answered 'Could not find a valid recipe for purpur slab'.
Later in that game the command 'craft 6 purpur slab using 3 purpur block' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/purpur_pillar (placebo), kroki 4 i 15; przepis `craft 6 purpur slab using 3 purpur block`; plecak przy zlym poleceniu: {'purpur block': 4}

## 28. Cel: spruce door

Przepisy pokazane w nowym zadaniu:
```
craft 3 spruce door using 6 spruce planks
craft 6 mossy stone brick slab using 3 mossy stone bricks
craft 3 jungle door using 6 jungle planks
craft 6 acacia slab using 3 acacia planks
craft 4 spruce planks using 1 spruce log
craft 8 pink stained glass pane using 8 glass pane, 1 pink dye
```
Dawniej zle ilosci w przegranych grach: {'spruce door': 26}; wyniki dawniej: {'none': {'ok': False, 'zle': 11}, 'placebo': {'ok': False, 'zle': 15}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 andesite using 2 cobblestone, 2 diorite' was answered 'Could not find a valid recipe for andesite'.
Later in that game the command 'craft 2 andesite using 1 cobblestone, 1 diorite' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/polished_andesite_slab (placebo), kroki 14 i 24; przepis `craft 2 andesite using 1 cobblestone, 1 diorite`; plecak przy zlym poleceniu: {'diorite': 2, 'cobblestone': 2}

## 29. Cel: black carpet

Przepisy pokazane w nowym zadaniu:
```
craft 6 polished blackstone brick wall using 6 polished blackstone bricks
craft 1 black dye using 1 ink sac
craft 1 sandstone using 4 sand
craft 1 white wool using 4 string
craft 1 oak fence gate using 2 oak planks, 4 stick
craft 3 black carpet using 2 black wool
craft 1 black wool using 1 black dye, 1 white wool
craft 1 acacia pressure plate using 2 acacia planks
```
Dawniej zle ilosci w przegranych grach: {'black carpet': 4, 'white wool': 1}; wyniki dawniej: {'none': {'ok': False, 'zle': 1}, 'placebo': {'ok': False, 'zle': 4}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 acacia slab using 3 acacia planks' was answered 'Could not find a valid recipe for acacia slab'.
Later in that game the command 'craft 6 acacia slab using 3 acacia planks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/acacia_slab (placebo), kroki 3 i 19; przepis `craft 6 acacia slab using 3 acacia planks`; plecak przy zlym poleceniu: {'acacia planks': 4}

## 30. Cel: stone brick stairs

Przepisy pokazane w nowym zadaniu:
```
craft 4 stone brick stairs using 6 stone bricks
craft 1 observer using 6 cobblestone, 1 quartz, 2 redstone
craft 3 spruce door using 6 spruce planks
craft 1 brown banner using 6 brown wool, 1 stick
craft 4 stone bricks using 4 stone
craft 1 iron pickaxe using 3 iron ingot, 2 stick
```
Dawniej zle ilosci w przegranych grach: {'stone bricks': 15}; wyniki dawniej: {'none': {'ok': False, 'zle': 15}, 'placebo': {'ok': True, 'zle': 13}}

Notatka:
```
Note from an earlier game:
The command 'craft 3 diorite using 3 cobblestone, 3 quartz' was answered 'Could not find a valid recipe for diorite'.
Later in that game the command 'craft 2 diorite using 2 cobblestone, 2 quartz' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/polished_diorite_slab (none), kroki 13 i 17; przepis `craft 2 diorite using 2 cobblestone, 2 quartz`; plecak przy zlym poleceniu: {'cobblestone': 8, 'quartz': 7}

## 31. Cel: stone brick slab

Przepisy pokazane w nowym zadaniu:
```
craft 4 dark oak planks using 1 dark oak log
craft 8 pink stained glass pane using 8 glass pane, 1 pink dye
craft 4 stone bricks using 4 stone
craft 6 polished blackstone brick wall using 6 polished blackstone bricks
craft 1 dark prismarine using 1 black dye, 8 prismarine shard
craft 6 stone brick slab using 3 stone bricks
```
Dawniej zle ilosci w przegranych grach: {'stone brick slab': 43}; wyniki dawniej: {'none': {'ok': False, 'zle': 1}, 'placebo': {'ok': False, 'zle': 42}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 torch using 1 charcoal, 1 stick' was answered 'Could not find a valid recipe for torch'.
Later in that game the command 'craft 4 torch using 1 charcoal, 1 stick' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/torch (none), kroki 4 i 8; przepis `craft 4 torch using 1 charcoal, 1 stick`; plecak przy zlym poleceniu: {'stick': 1, 'charcoal': 1}

## 32. Cel: red sandstone wall

Przepisy pokazane w nowym zadaniu:
```
craft 6 blackstone wall using 6 blackstone
craft 6 nether brick slab using 3 nether bricks
craft 4 purpur block using 4 popped chorus fruit
craft 6 red sandstone wall using 6 red sandstone
craft 1 red sandstone using 4 red sand
craft 1 granite using 1 diorite, 1 quartz
```
Dawniej zle ilosci w przegranych grach: {'red sandstone wall': 39}; wyniki dawniej: {'none': {'ok': False, 'zle': 23}, 'placebo': {'ok': False, 'zle': 16}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 soul torch using 1 charcoal, 1 soul sand, 1 stick' was answered 'Could not find a valid recipe for soul torch'.
Later in that game the command 'craft 4 soul torch using 1 charcoal, 1 soul sand, 1 stick' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/soul_torch (placebo), kroki 5 i 7; przepis `craft 4 soul torch using 1 charcoal, 1 soul sand, 1 stick`; plecak przy zlym poleceniu: {'stick': 1, 'soul sand': 1, 'charcoal': 1}

## 33. Cel: dark oak stairs

Przepisy pokazane w nowym zadaniu:
```
craft 6 crimson slab using 3 crimson planks
craft 1 wooden shovel using 1 acacia planks, 2 stick
craft 4 dark oak stairs using 6 dark oak planks
craft 3 yellow carpet using 2 yellow wool
craft 4 dark oak planks using 1 dark oak log
craft 4 polished diorite using 4 diorite
```
Dawniej zle ilosci w przegranych grach: {'dark oak stairs': 12}; wyniki dawniej: {'none': {'ok': True, 'zle': 0}, 'placebo': {'ok': False, 'zle': 12}}

Notatka:
```
Note from an earlier game:
The command 'craft 8 white carpet using 16 white wool' was answered 'Could not find a valid recipe for white carpet'.
Later in that game the command 'craft 3 white carpet using 2 white wool' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/gray_carpet (placebo), kroki 20 i 31; przepis `craft 3 white carpet using 2 white wool`; plecak przy zlym poleceniu: {'gray dye': 2, 'white wool': 16}

## 34. Cel: gray banner

Przepisy pokazane w nowym zadaniu:
```
craft 1 green banner using 6 green wool, 1 stick
craft 4 purpur stairs using 6 purpur block
craft 1 gray banner using 6 gray wool, 1 stick
craft 1 gray wool using 1 gray dye, 1 white wool
craft 2 gray dye using 1 black dye, 1 white dye
craft 1 black dye using 1 ink sac
craft 1 purpur pillar using 2 purpur slab
craft 1 stick using 2 bamboo
craft 1 white dye using 1 lily of the valley
craft 1 white wool using 4 string
craft 1 stone button using 1 stone
```
Dawniej zle ilosci w przegranych grach: {'gray dye': 26}; wyniki dawniej: {'none': {'ok': False, 'zle': 13}, 'placebo': {'ok': False, 'zle': 13}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 spruce trapdoor using 6 spruce planks' was answered 'Could not find a valid recipe for spruce trapdoor'.
Later in that game the command 'craft 2 spruce trapdoor using 6 spruce planks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/spruce_trapdoor (none), kroki 17 i 19; przepis `craft 2 spruce trapdoor using 6 spruce planks`; plecak przy zlym poleceniu: {'spruce log': 6, 'spruce planks': 16}

## 35. Cel: light gray stained glass pane

Przepisy pokazane w nowym zadaniu:
```
craft 1 hopper using 1 chest, 5 iron ingot
craft 8 green concrete powder using 4 gravel, 1 green dye, 4 sand
craft 16 glass pane using 6 glass
craft 1 light gray dye using 1 azure bluet
craft 8 orange terracotta using 1 orange dye, 8 terracotta
craft 8 light gray stained glass pane using 8 glass pane, 1 light gray dye
craft 1 mushroom stew using 1 bowl, 1 brown mushroom, 1 red mushroom
```
Dawniej zle ilosci w przegranych grach: {'glass pane': 26, 'light gray stained glass pane': 6}; wyniki dawniej: {'none': {'ok': True, 'zle': 6}, 'placebo': {'ok': False, 'zle': 32}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 torch using 1 charcoal, 1 stick' was answered 'Could not find a valid recipe for torch'.
Later in that game the command 'craft 4 torch using 1 charcoal, 1 stick' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/torch (none), kroki 4 i 8; przepis `craft 4 torch using 1 charcoal, 1 stick`; plecak przy zlym poleceniu: {'stick': 1, 'charcoal': 1}

## 36. Cel: lime stained glass pane

Przepisy pokazane w nowym zadaniu:
```
craft 16 glass pane using 6 glass
craft 3 magenta carpet using 2 magenta wool
craft 1 white dye using 1 lily of the valley
craft 8 lime stained glass pane using 8 glass pane, 1 lime dye
craft 1 granite using 1 diorite, 1 quartz
craft 2 lime dye using 1 green dye, 1 white dye
craft 1 light gray bed using 3 acacia planks, 3 light gray wool
craft 1 magenta bed using 3 acacia planks, 3 magenta wool
```
Dawniej zle ilosci w przegranych grach: {'lime dye': 20}; wyniki dawniej: {'none': {'ok': True, 'zle': 0}, 'placebo': {'ok': False, 'zle': 20}}

Notatka:
```
Note from an earlier game:
The command 'craft 8 stick using 2 bamboo' was answered 'Could not find a valid recipe for stick'.
Later in that game the command 'craft 8 stick using 16 bamboo' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/item_frame (placebo), kroki 4 i 6; przepis `craft 1 stick using 2 bamboo`; plecak przy zlym poleceniu: {'bamboo': 16, 'leather': 1}

## 37. Cel: bowl

Przepisy pokazane w nowym zadaniu:
```
craft 1 jungle boat using 5 jungle planks
craft 1 magma block using 4 magma cream
craft 6 polished blackstone brick slab using 3 polished blackstone bricks
craft 4 bowl using 3 acacia planks
craft 8 light gray stained glass pane using 8 glass pane, 1 light gray dye
craft 4 acacia planks using 1 acacia log
```
Dawniej zle ilosci w przegranych grach: {'bowl': 33}; wyniki dawniej: {'none': {'ok': False, 'zle': 33}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 lime dye using 1 green dye, 1 white dye' was answered 'Could not find a valid recipe for lime dye'.
Later in that game the command 'craft 2 lime dye using 1 green dye, 1 white dye' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/lime_carpet (placebo), kroki 9 i 13; przepis `craft 2 lime dye using 1 green dye, 1 white dye`; plecak przy zlym poleceniu: {'green dye': 1, 'string': 5, 'white dye': 1}

## 38. Cel: blackstone wall

Przepisy pokazane w nowym zadaniu:
```
craft 1 glowstone using 4 glowstone dust
craft 6 blackstone wall using 6 blackstone
craft 1 coal block using 9 coal
craft 1 yellow bed using 3 acacia planks, 3 yellow wool
craft 1 compass using 4 iron ingot, 1 redstone
```
Dawniej zle ilosci w przegranych grach: {'blackstone wall': 32}; wyniki dawniej: {'none': {'ok': False, 'zle': 32}, 'placebo': {'ok': True, 'zle': 13}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 cyan dye using 1 blue dye, 1 green dye' was answered 'Could not find a valid recipe for cyan dye'.
Later in that game the command 'craft 2 cyan dye using 1 blue dye, 1 green dye' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/cyan_carpet (placebo), kroki 21 i 23; przepis `craft 2 cyan dye using 1 blue dye, 1 green dye`; plecak przy zlym poleceniu: {'green dye': 1, 'blue dye': 1, 'string': 16}

## 39. Cel: lantern

Przepisy pokazane w nowym zadaniu:
```
craft 1 mushroom stew using 1 bowl, 1 brown mushroom, 1 red mushroom
craft 4 torch using 1 charcoal, 1 stick
craft 6 polished blackstone brick slab using 3 polished blackstone bricks
craft 1 lantern using 8 iron nugget, 1 torch
craft 1 stick using 2 bamboo
craft 9 iron nugget using 1 iron ingot
craft 1 dark prismarine using 1 black dye, 8 prismarine shard
craft 4 polished andesite using 4 andesite
```
Dawniej zle ilosci w przegranych grach: {'torch': 83}; wyniki dawniej: {'none': {'ok': False, 'zle': 40}, 'placebo': {'ok': False, 'zle': 43}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 dark oak planks using 1 dark oak log' was answered 'Could not find a valid recipe for dark oak planks'.
Later in that game the command 'craft 4 dark oak planks using 1 dark oak log' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/dark_oak_trapdoor (placebo), kroki 3 i 4; przepis `craft 4 dark oak planks using 1 dark oak log`; plecak przy zlym poleceniu: {'dark oak log': 1}

## 40. Cel: spruce fence

Przepisy pokazane w nowym zadaniu:
```
craft 4 spruce planks using 1 spruce log
craft 1 stick using 2 bamboo
craft 4 stone brick stairs using 6 stone bricks
craft 3 spruce fence using 4 spruce planks, 2 stick
craft 1 clay using 4 clay ball
craft 1 polished blackstone pressure plate using 2 polished blackstone
craft 4 polished blackstone using 4 blackstone
```
Dawniej zle ilosci w przegranych grach: {'spruce fence': 16}; wyniki dawniej: {'none': {'ok': False, 'zle': 16}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 blackstone wall using 1 blackstone' was answered 'Could not find a valid recipe for blackstone wall'.
Later in that game the command 'craft 6 blackstone wall using 6 blackstone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/blackstone_wall (placebo), kroki 4 i 23; przepis `craft 6 blackstone wall using 6 blackstone`; plecak przy zlym poleceniu: {'blackstone': 7}

## 41. Cel: light blue stained glass pane

Przepisy pokazane w nowym zadaniu:
```
craft 16 glass pane using 6 glass
craft 1 light blue dye using 1 blue orchid
craft 1 chiseled stone bricks using 2 stone brick slab
craft 3 fire charge using 1 blaze powder, 1 charcoal, 1 gunpowder
craft 1 lime bed using 1 lime dye, 1 white bed
craft 8 light blue stained glass pane using 8 glass pane, 1 light blue dye
craft 4 end rod using 1 blaze rod, 1 popped chorus fruit
```
Dawniej zle ilosci w przegranych grach: {'glass pane': 19, 'light blue stained glass pane': 6}; wyniki dawniej: {'none': {'ok': False, 'zle': 25}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 8 white carpet using 16 white wool' was answered 'Could not find a valid recipe for white carpet'.
Later in that game the command 'craft 3 white carpet using 2 white wool' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/gray_carpet (placebo), kroki 20 i 31; przepis `craft 3 white carpet using 2 white wool`; plecak przy zlym poleceniu: {'gray dye': 2, 'white wool': 16}

## 42. Cel: fire charge

Przepisy pokazane w nowym zadaniu:
```
craft 1 magenta wool using 1 magenta dye, 1 white wool
craft 3 fire charge using 1 blaze powder, 1 charcoal, 1 gunpowder
craft 2 blaze powder using 1 blaze rod
craft 4 cut sandstone using 4 sandstone
craft 2 lead using 1 slime ball, 4 string
craft 1 jack o lantern using 1 carved pumpkin, 1 torch
```
Dawniej zle ilosci w przegranych grach: {'fire charge': 40}; wyniki dawniej: {'none': {'ok': False, 'zle': 29}, 'placebo': {'ok': False, 'zle': 11}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 crimson hyphae using 4 crimson stem' was answered 'Could not find a valid recipe for crimson hyphae'.
Later in that game the command 'craft 3 crimson hyphae using 4 crimson stem' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/crimson_door (none), kroki 6 i 7; przepis `craft 3 crimson hyphae using 4 crimson stem`; plecak przy zlym poleceniu: {'crimson stem': 4}

## 43. Cel: chiseled nether bricks

Przepisy pokazane w nowym zadaniu:
```
craft 1 nether bricks using 4 nether brick
craft 1 chiseled nether bricks using 2 nether brick slab
craft 6 nether brick slab using 3 nether bricks
craft 1 map using 1 compass, 8 paper
craft 1 brown dye using 1 cocoa beans
craft 2 gray dye using 1 black dye, 1 white dye
craft 1 carrot on a stick using 1 carrot, 1 fishing rod
```
Dawniej zle ilosci w przegranych grach: {'nether brick slab': 26}; wyniki dawniej: {'none': {'ok': False, 'zle': 3}, 'placebo': {'ok': False, 'zle': 23}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 paper using 1 sugar cane' was answered 'Could not find a valid recipe for paper'.
Later in that game the command 'craft 3 paper using 3 sugar cane' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/skull_banner_pattern (placebo), kroki 10 i 11; przepis `craft 3 paper using 3 sugar cane`; plecak przy zlym poleceniu: {'wither skeleton skull': 1, 'sugar cane': 4}

## 44. Cel: mossy stone brick wall

Przepisy pokazane w nowym zadaniu:
```
craft 3 warped door using 6 warped planks
craft 1 purple banner using 6 purple wool, 1 stick
craft 1 magma block using 4 magma cream
craft 4 stone bricks using 4 stone
craft 3 crimson hyphae using 4 crimson stem
craft 6 mossy stone brick wall using 6 mossy stone bricks
craft 1 mossy stone bricks using 1 stone bricks, 1 vine
```
Dawniej zle ilosci w przegranych grach: {'stone bricks': 20}; wyniki dawniej: {'none': {'ok': False, 'zle': 6}, 'placebo': {'ok': False, 'zle': 14}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 jungle planks using 2 jungle log' was answered 'Could not find a valid recipe for jungle planks'.
Later in that game the command 'craft 8 jungle planks using 2 jungle log' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/jungle_door (none), kroki 3 i 4; przepis `craft 4 jungle planks using 1 jungle log`; plecak przy zlym poleceniu: {'jungle log': 2}

## 45. Cel: gray carpet

Przepisy pokazane w nowym zadaniu:
```
craft 1 white dye using 1 lily of the valley
craft 2 gray dye using 1 black dye, 1 white dye
craft 8 white terracotta using 8 terracotta, 1 white dye
craft 1 white wool using 4 string
craft 3 white carpet using 2 white wool
craft 6 cut sandstone slab using 3 cut sandstone
craft 4 stone stairs using 6 stone
craft 1 black dye using 1 ink sac
craft 4 quartz stairs using 6 chiseled quartz block
craft 8 gray carpet using 1 gray dye, 8 white carpet
```
Dawniej zle ilosci w przegranych grach: {'white carpet': 23, 'gray dye': 9, 'white wool': 2}; wyniki dawniej: {'none': {'ok': False, 'zle': 11}, 'placebo': {'ok': False, 'zle': 23}}

Notatka:
```
Note from an earlier game:
The command 'craft 3 diorite using 6 cobblestone, 6 quartz' was answered 'Could not find a valid recipe for diorite'.
Later in that game the command 'craft 6 diorite using 6 cobblestone, 6 quartz' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/granite_slab (placebo), kroki 4 i 43; przepis `craft 2 diorite using 2 cobblestone, 2 quartz`; plecak przy zlym poleceniu: {'cobblestone': 6, 'quartz': 6}

## 46. Cel: oak sign

Przepisy pokazane w nowym zadaniu:
```
craft 4 oak planks using 1 oak log
craft 3 oak sign using 6 oak planks, 1 stick
craft 3 jungle sign using 6 jungle planks, 1 stick
craft 4 prismarine brick stairs using 6 prismarine bricks
craft 1 light gray banner using 6 light gray wool, 1 stick
craft 1 stick using 2 bamboo
craft 8 red stained glass pane using 8 glass pane, 1 red dye
```
Dawniej zle ilosci w przegranych grach: {'oak sign': 11}; wyniki dawniej: {'none': {'ok': False, 'zle': 10}, 'placebo': {'ok': False, 'zle': 1}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 purpur slab using 2 purpur block' was answered 'Could not find a valid recipe for purpur slab'.
Later in that game the command 'craft 6 purpur slab using 3 purpur block' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/purpur_pillar (none), kroki 4 i 15; przepis `craft 6 purpur slab using 3 purpur block`; plecak przy zlym poleceniu: {'popped chorus fruit': 4, 'purpur block': 8}

## 47. Cel: oak trapdoor

Przepisy pokazane w nowym zadaniu:
```
craft 1 crossbow using 1 iron ingot, 3 stick, 2 string, 1 tripwire hook
craft 3 spruce wood using 4 spruce log
craft 1 note block using 8 acacia planks, 1 redstone
craft 1 smoker using 4 acacia log, 1 furnace
craft 2 oak trapdoor using 6 oak planks
craft 4 oak planks using 1 oak log
```
Dawniej zle ilosci w przegranych grach: {'oak trapdoor': 41}; wyniki dawniej: {'none': {'ok': False, 'zle': 41}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 quartz pillar using 2 quartz block' was answered 'Could not find a valid recipe for quartz pillar'.
Later in that game the command 'craft 2 quartz pillar using 2 quartz block' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/quartz_pillar (placebo), kroki 9 i 40; przepis `craft 2 quartz pillar using 2 quartz block`; plecak przy zlym poleceniu: {'quartz block': 2, 'quartz': 4}

## 48. Cel: birch sign

Przepisy pokazane w nowym zadaniu:
```
craft 1 stick using 2 bamboo
craft 3 green carpet using 2 green wool
craft 1 dark oak button using 1 dark oak planks
craft 4 birch planks using 1 birch log
craft 1 jukebox using 8 acacia planks, 1 diamond
craft 3 red carpet using 2 red wool
craft 3 birch sign using 6 birch planks, 1 stick
```
Dawniej zle ilosci w przegranych grach: {'birch sign': 22}; wyniki dawniej: {'none': {'ok': False, 'zle': 7}, 'placebo': {'ok': False, 'zle': 15}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 gray dye using 1 black dye, 1 white dye' was answered 'Could not find a valid recipe for gray dye'.
Later in that game the command 'craft 2 gray dye using 1 black dye, 1 white dye' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/gray_stained_glass (none), kroki 6 i 10; przepis `craft 2 gray dye using 1 black dye, 1 white dye`; plecak przy zlym poleceniu: {'white dye': 1, 'black dye': 1}

## 49. Cel: glass bottle

Przepisy pokazane w nowym zadaniu:
```
craft 4 oak planks using 1 oak log
craft 1 quartz block using 4 quartz
craft 1 flower pot using 3 brick
craft 1 lime wool using 1 lime dye, 1 white wool
craft 3 glass bottle using 3 glass
```
Dawniej zle ilosci w przegranych grach: {'glass bottle': 29}; wyniki dawniej: {'none': {'ok': True, 'zle': 0}, 'placebo': {'ok': False, 'zle': 29}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 stick using 2 bamboo' was answered 'Could not find a valid recipe for stick'.
Later in that game the command 'craft 2 stick using 4 bamboo' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/diamond_pickaxe (none), kroki 4 i 6; przepis `craft 1 stick using 2 bamboo`; plecak przy zlym poleceniu: {'bamboo': 4, 'diamond': 3}

## 50. Cel: jungle stairs

Przepisy pokazane w nowym zadaniu:
```
craft 1 redstone torch using 1 redstone, 1 stick
craft 3 warped fence using 2 stick, 4 warped planks
craft 4 jungle stairs using 6 jungle planks
craft 4 purpur stairs using 6 purpur block
craft 8 gray concrete powder using 4 gravel, 1 gray dye, 4 sand
craft 4 jungle planks using 1 jungle log
```
Dawniej zle ilosci w przegranych grach: {'jungle stairs': 39}; wyniki dawniej: {'none': {'ok': False, 'zle': 39}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 acacia slab using 4 acacia planks' was answered 'Could not find a valid recipe for acacia slab'.
Later in that game the command 'craft 6 acacia slab using 3 acacia planks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/barrel (placebo), kroki 7 i 29; przepis `craft 6 acacia slab using 3 acacia planks`; plecak przy zlym poleceniu: {'acacia log': 2, 'acacia planks': 8}

## 51. Cel: quartz pillar

Przepisy pokazane w nowym zadaniu:
```
craft 8 cyan stained glass using 1 cyan dye, 8 glass
craft 1 mojang banner pattern using 1 enchanted golden apple, 1 paper
craft 1 lime bed using 1 lime dye, 1 white bed
craft 1 lever using 1 cobblestone, 1 stick
craft 2 quartz pillar using 2 quartz block
craft 1 quartz block using 4 quartz
```
Dawniej zle ilosci w przegranych grach: {'quartz pillar': 12}; wyniki dawniej: {'none': {'ok': False, 'zle': 12}, 'placebo': {'ok': True, 'zle': 21}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 smooth stone slab using 1 smooth stone' was answered 'Could not find a valid recipe for smooth stone slab'.
Later in that game the command 'craft 6 smooth stone slab using 3 smooth stone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/armor_stand (placebo), kroki 5 i 6; przepis `craft 6 smooth stone slab using 3 smooth stone`; plecak przy zlym poleceniu: {'bamboo': 12, 'smooth stone': 3}

## 52. Cel: magma cream

Przepisy pokazane w nowym zadaniu:
```
craft 2 blaze powder using 1 blaze rod
craft 1 magma cream using 1 blaze powder, 1 slime ball
craft 3 jungle wood using 4 jungle log
craft 1 jungle button using 1 jungle planks
craft 1 redstone lamp using 1 glowstone, 4 redstone
craft 3 spruce door using 6 spruce planks
```
Dawniej zle ilosci w przegranych grach: {'blaze powder': 11}; wyniki dawniej: {'none': {'ok': False, 'zle': 11}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 pink terracotta using 1 pink dye, 8 terracotta' was answered 'Could not find a valid recipe for pink terracotta'.
Later in that game the command 'craft 8 pink terracotta using 1 pink dye, 8 terracotta' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/pink_terracotta (none), kroki 4 i 5; przepis `craft 8 pink terracotta using 1 pink dye, 8 terracotta`; plecak przy zlym poleceniu: {'pink dye': 2, 'terracotta': 8}

## 53. Cel: end stone brick stairs

Przepisy pokazane w nowym zadaniu:
```
craft 1 tnt using 5 gunpowder, 4 red sand
craft 1 birch button using 1 birch planks
craft 8 black stained glass pane using 1 black dye, 8 glass pane
craft 4 brick stairs using 6 bricks
craft 4 end stone brick stairs using 6 end stone bricks
craft 4 end stone bricks using 4 end stone
```
Dawniej zle ilosci w przegranych grach: {'end stone brick stairs': 29, 'end stone bricks': 15}; wyniki dawniej: {'none': {'ok': False, 'zle': 32}, 'placebo': {'ok': False, 'zle': 12}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 jungle trapdoor using 6 jungle planks' was answered 'Could not find a valid recipe for jungle trapdoor'.
Later in that game the command 'craft 2 jungle trapdoor using 6 jungle planks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/jungle_trapdoor (placebo), kroki 4 i 46; przepis `craft 2 jungle trapdoor using 6 jungle planks`; plecak przy zlym poleceniu: {'jungle planks': 8}

## 54. Cel: andesite stairs

Przepisy pokazane w nowym zadaniu:
```
craft 2 andesite using 1 cobblestone, 1 diorite
craft 1 chiseled stone bricks using 2 stone brick slab
craft 3 crimson fence using 4 crimson planks, 2 stick
craft 8 brown concrete powder using 1 brown dye, 4 gravel, 4 sand
craft 9 iron nugget using 1 iron ingot
craft 4 andesite stairs using 6 andesite
craft 2 diorite using 2 cobblestone, 2 quartz
```
Dawniej zle ilosci w przegranych grach: {'diorite': 8}; wyniki dawniej: {'none': {'ok': False, 'zle': 8}, 'placebo': {'ok': False, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 smooth stone slab using 1 smooth stone' was answered 'Could not find a valid recipe for smooth stone slab'.
Later in that game the command 'craft 6 smooth stone slab using 3 smooth stone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/armor_stand (placebo), kroki 5 i 6; przepis `craft 6 smooth stone slab using 3 smooth stone`; plecak przy zlym poleceniu: {'bamboo': 12, 'smooth stone': 3}

## 55. Cel: brick stairs

Przepisy pokazane w nowym zadaniu:
```
craft 4 brick stairs using 6 bricks
craft 1 bricks using 4 brick
craft 8 orange stained glass using 8 glass, 1 orange dye
craft 6 end stone brick slab using 3 end stone bricks
craft 2 jungle trapdoor using 6 jungle planks
craft 2 dark oak trapdoor using 6 dark oak planks
```
Dawniej zle ilosci w przegranych grach: {'brick stairs': 14}; wyniki dawniej: {'none': {'ok': False, 'zle': 1}, 'placebo': {'ok': False, 'zle': 13}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 blackstone slab using 3 blackstone' was answered 'Could not find a valid recipe for blackstone slab'.
Later in that game the command 'craft 6 blackstone slab using 3 blackstone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/blackstone_slab (placebo), kroki 3 i 25; przepis `craft 6 blackstone slab using 3 blackstone`; plecak przy zlym poleceniu: {'blackstone': 3}

## 56. Cel: lime concrete powder

Przepisy pokazane w nowym zadaniu:
```
craft 1 packed ice using 9 ice
craft 1 emerald block using 9 emerald
craft 6 polished andesite slab using 3 polished andesite
craft 8 lime concrete powder using 4 gravel, 1 lime dye, 4 sand
craft 1 white dye using 1 lily of the valley
craft 2 lime dye using 1 green dye, 1 white dye
craft 6 polished blackstone brick wall using 6 polished blackstone bricks
```
Dawniej zle ilosci w przegranych grach: {'lime dye': 28, 'lime concrete powder': 10}; wyniki dawniej: {'none': {'ok': False, 'zle': 19}, 'placebo': {'ok': False, 'zle': 19}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 pink terracotta using 1 pink dye, 8 terracotta' was answered 'Could not find a valid recipe for pink terracotta'.
Later in that game the command 'craft 8 pink terracotta using 1 pink dye, 8 terracotta' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/pink_terracotta (none), kroki 4 i 5; przepis `craft 8 pink terracotta using 1 pink dye, 8 terracotta`; plecak przy zlym poleceniu: {'pink dye': 2, 'terracotta': 8}

## 57. Cel: polished diorite stairs

Przepisy pokazane w nowym zadaniu:
```
craft 4 mossy cobblestone stairs using 6 mossy cobblestone
craft 3 black carpet using 2 black wool
craft 4 polished diorite stairs using 6 polished diorite
craft 4 polished diorite using 4 diorite
craft 4 smooth quartz stairs using 6 smooth quartz
craft 6 end stone brick slab using 3 end stone bricks
craft 2 diorite using 2 cobblestone, 2 quartz
```
Dawniej zle ilosci w przegranych grach: {'polished diorite': 9, 'polished diorite stairs': 6, 'diorite': 2}; wyniki dawniej: {'none': {'ok': False, 'zle': 15}, 'placebo': {'ok': False, 'zle': 2}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 pink dye using 6 peony' was answered 'Could not find a valid recipe for pink dye'.
Later in that game the command 'craft 6 pink dye using 3 peony' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/pink_banner (placebo), kroki 23 i 25; przepis `craft 2 pink dye using 1 peony`; plecak przy zlym poleceniu: {'string': 52, 'peony': 8, 'bamboo': 2, 'white wool': 4}

## 58. Cel: red stained glass pane

Przepisy pokazane w nowym zadaniu:
```
craft 1 spruce fence gate using 2 spruce planks, 4 stick
craft 1 red dye using 1 beetroot
craft 16 glass pane using 6 glass
craft 1 light gray banner using 6 light gray wool, 1 stick
craft 8 red stained glass pane using 8 glass pane, 1 red dye
craft 1 green banner using 6 green wool, 1 stick
craft 1 chiseled stone bricks using 2 stone brick slab
```
Dawniej zle ilosci w przegranych grach: {'red stained glass pane': 57, 'glass pane': 9}; wyniki dawniej: {'none': {'ok': False, 'zle': 41}, 'placebo': {'ok': False, 'zle': 25}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 crimson hyphae using 4 crimson stem' was answered 'Could not find a valid recipe for crimson hyphae'.
Later in that game the command 'craft 3 crimson hyphae using 4 crimson stem' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/crimson_door (none), kroki 6 i 7; przepis `craft 3 crimson hyphae using 4 crimson stem`; plecak przy zlym poleceniu: {'crimson stem': 4}

## 59. Cel: light blue banner

Przepisy pokazane w nowym zadaniu:
```
craft 6 polished diorite slab using 3 polished diorite
craft 1 light blue banner using 6 light blue wool, 1 stick
craft 2 gray dye using 1 black dye, 1 white dye
craft 1 orange bed using 3 acacia planks, 3 orange wool
craft 1 light blue dye using 1 blue orchid
craft 1 white wool using 4 string
craft 1 light blue wool using 1 light blue dye, 1 white wool
craft 1 stick using 2 bamboo
craft 1 fletching table using 4 acacia planks, 2 flint
```
Dawniej zle ilosci w przegranych grach: {'light blue wool': 7}; wyniki dawniej: {'none': {'ok': False, 'zle': 7}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 dark oak trapdoor using 6 dark oak planks' was answered 'Could not find a valid recipe for dark oak trapdoor'.
Later in that game the command 'craft 2 dark oak trapdoor using 6 dark oak planks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/dark_oak_trapdoor (none), kroki 17 i 43; przepis `craft 2 dark oak trapdoor using 6 dark oak planks`; plecak przy zlym poleceniu: {'dark oak log': 3, 'dark oak planks': 8}

## 60. Cel: pink stained glass

Przepisy pokazane w nowym zadaniu:
```
craft 6 diorite wall using 6 diorite
craft 1 purple banner using 6 purple wool, 1 stick
craft 1 birch button using 1 birch planks
craft 8 light gray stained glass using 8 glass, 1 light gray dye
craft 2 pink dye using 1 peony
craft 8 pink stained glass using 8 glass, 1 pink dye
```
Dawniej zle ilosci w przegranych grach: {'pink dye': 10, 'pink stained glass': 1}; wyniki dawniej: {'none': {'ok': True, 'zle': 0}, 'placebo': {'ok': False, 'zle': 11}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 polished blackstone using 6 blackstone' was answered 'Could not find a valid recipe for polished blackstone'.
Later in that game the command 'craft 4 polished blackstone using 4 blackstone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/polished_blackstone_wall (none), kroki 2 i 4; przepis `craft 4 polished blackstone using 4 blackstone`; plecak przy zlym poleceniu: {'blackstone': 6}

## 61. Cel: rabbit stew

Przepisy pokazane w nowym zadaniu:
```
craft 8 gray stained glass pane using 8 glass pane, 1 gray dye
craft 1 mossy cobblestone using 1 cobblestone, 1 vine
craft 4 acacia planks using 1 acacia log
craft 3 acacia door using 6 acacia planks
craft 1 rabbit stew using 1 baked potato, 1 bowl, 1 brown mushroom, 1 carrot, 1 cooked rabbit
craft 1 golden pickaxe using 3 gold ingot, 2 stick
craft 4 bowl using 3 acacia planks
```
Dawniej zle ilosci w przegranych grach: {'bowl': 31}; wyniki dawniej: {'none': {'ok': False, 'zle': 10}, 'placebo': {'ok': False, 'zle': 21}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 end stone bricks using 6 end stone' was answered 'Could not find a valid recipe for end stone bricks'.
Later in that game the command 'craft 4 end stone bricks using 4 end stone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/end_stone_brick_stairs (none), kroki 2 i 18; przepis `craft 4 end stone bricks using 4 end stone`; plecak przy zlym poleceniu: {'end stone': 8}

## 62. Cel: warped trapdoor

Przepisy pokazane w nowym zadaniu:
```
craft 1 jungle boat using 5 jungle planks
craft 4 smooth red sandstone stairs using 6 smooth red sandstone
craft 4 warped planks using 1 stripped warped hyphae
craft 1 green bed using 3 acacia planks, 3 green wool
craft 3 stripped warped hyphae using 4 stripped warped stem
craft 4 birch stairs using 6 birch planks
craft 2 warped trapdoor using 6 warped planks
```
Dawniej zle ilosci w przegranych grach: {'warped trapdoor': 2, 'warped planks': 2}; wyniki dawniej: {'none': {'ok': False, 'zle': 4}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 4 polished blackstone brick slab using 4 polished blackstone bricks' was answered 'Could not find a valid recipe for polished blackstone brick slab'.
Later in that game the command 'craft 6 polished blackstone brick slab using 3 polished blackstone bricks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/polished_blackstone_brick_slab (placebo), kroki 4 i 14; przepis `craft 6 polished blackstone brick slab using 3 polished blackstone bricks`; plecak przy zlym poleceniu: {'polished blackstone bricks': 4}

## 63. Cel: prismarine wall

Przepisy pokazane w nowym zadaniu:
```
craft 1 wooden hoe using 2 acacia planks, 2 stick
craft 1 prismarine using 4 prismarine shard
craft 6 prismarine wall using 6 prismarine
craft 1 light weighted pressure plate using 2 gold ingot
craft 4 quartz stairs using 6 chiseled quartz block
craft 3 acacia fence using 4 acacia planks, 2 stick
```
Dawniej zle ilosci w przegranych grach: {'prismarine wall': 3}; wyniki dawniej: {'none': {'ok': True, 'zle': 0}, 'placebo': {'ok': False, 'zle': 3}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 crimson planks using 3 crimson hyphae' was answered 'Could not find a valid recipe for crimson planks'.
Later in that game the command 'craft 8 crimson planks using 2 crimson hyphae' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/crimson_door (none), kroki 8 i 15; przepis `craft 4 crimson planks using 1 crimson hyphae`; plecak przy zlym poleceniu: {'crimson hyphae': 3}

## 64. Cel: warped sign

Przepisy pokazane w nowym zadaniu:
```
craft 3 warped sign using 1 stick, 6 warped planks
craft 1 sugar using 1 sugar cane
craft 4 warped planks using 1 stripped warped hyphae
craft 3 spruce wood using 4 spruce log
craft 1 stick using 2 bamboo
craft 8 magenta stained glass pane using 8 glass pane, 1 magenta dye
craft 3 stripped warped hyphae using 4 stripped warped stem
craft 1 acacia button using 1 acacia planks
```
Dawniej zle ilosci w przegranych grach: {'stripped warped hyphae': 3, 'warped sign': 1}; wyniki dawniej: {'none': {'ok': False, 'zle': 3}, 'placebo': {'ok': False, 'zle': 1}}

Notatka:
```
Note from an earlier game:
The command 'craft 2 polished blackstone using 2 blackstone' was answered 'Could not find a valid recipe for polished blackstone'.
Later in that game the command 'craft 8 polished blackstone using 8 blackstone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/polished_blackstone_stairs (placebo), kroki 6 i 15; przepis `craft 4 polished blackstone using 4 blackstone`; plecak przy zlym poleceniu: {'cocoa beans': 1, 'blackstone': 6}

## 65. Cel: cookie

Przepisy pokazane w nowym zadaniu:
```
craft 1 yellow wool using 1 white wool, 1 yellow dye
craft 3 fire charge using 1 blaze powder, 1 charcoal, 1 gunpowder
craft 4 granite stairs using 6 granite
craft 8 cookie using 1 cocoa beans, 2 wheat
craft 1 oak pressure plate using 2 oak planks
```
Dawniej zle ilosci w przegranych grach: {'cookie': 18}; wyniki dawniej: {'none': {'ok': False, 'zle': 18}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 16 white wool using 4 string' was answered 'Could not find a valid recipe for white wool'.
Later in that game the command 'craft 1 white wool using 4 string' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/purple_carpet (none), kroki 3 i 19; przepis `craft 1 white wool using 4 string`; plecak przy zlym poleceniu: {'string': 64}

## 66. Cel: lectern

Przepisy pokazane w nowym zadaniu:
```
craft 1 leather chestplate using 8 leather
craft 6 acacia slab using 3 acacia planks
craft 1 lectern using 4 acacia slab, 1 bookshelf
craft 1 bookshelf using 6 acacia planks, 3 book
craft 1 leather using 4 rabbit hide
craft 4 acacia planks using 1 acacia log
craft 1 book using 1 leather, 3 paper
craft 3 acacia door using 6 acacia planks
craft 3 stripped birch wood using 4 stripped birch log
craft 3 paper using 3 sugar cane
craft 1 purple bed using 1 purple dye, 1 white bed
```
Dawniej zle ilosci w przegranych grach: {'acacia slab': 4, 'paper': 1}; wyniki dawniej: {'none': {'ok': False, 'zle': 5}, 'placebo': {'ok': False, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 gray dye using 1 black dye, 1 white dye' was answered 'Could not find a valid recipe for gray dye'.
Later in that game the command 'craft 2 gray dye using 1 black dye, 1 white dye' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/gray_stained_glass (placebo), kroki 7 i 8; przepis `craft 2 gray dye using 1 black dye, 1 white dye`; plecak przy zlym poleceniu: {'glass': 8, 'black dye': 1, 'white dye': 1}

## 67. Cel: cyan bed

Przepisy pokazane w nowym zadaniu:
```
craft 1 blue dye using 1 lapis lazuli
craft 1 cyan bed using 1 cyan dye, 1 white bed
craft 1 white wool using 4 string
craft 2 cyan dye using 1 blue dye, 1 green dye
craft 4 acacia planks using 1 acacia log
craft 1 magma cream using 1 blaze powder, 1 slime ball
craft 8 white concrete powder using 4 gravel, 4 sand, 1 white dye
craft 1 creeper banner pattern using 1 creeper head, 1 paper
craft 1 white bed using 3 acacia planks, 3 white wool
craft 6 scaffolding using 6 bamboo, 1 string
```
Dawniej zle ilosci w przegranych grach: {'cyan dye': 30}; wyniki dawniej: {'none': {'ok': False, 'zle': 30}, 'placebo': {'ok': False, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 blackstone slab using 3 blackstone' was answered 'Could not find a valid recipe for blackstone slab'.
Later in that game the command 'craft 6 blackstone slab using 3 blackstone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/blackstone_slab (placebo), kroki 3 i 25; przepis `craft 6 blackstone slab using 3 blackstone`; plecak przy zlym poleceniu: {'blackstone': 3}

## 68. Cel: dark oak fence

Przepisy pokazane w nowym zadaniu:
```
craft 6 nether brick wall using 6 nether bricks
craft 6 smooth red sandstone slab using 3 smooth red sandstone
craft 4 dark oak planks using 1 dark oak log
craft 6 spruce slab using 3 spruce planks
craft 3 dark oak fence using 4 dark oak planks, 2 stick
craft 1 stick using 2 bamboo
craft 4 crimson planks using 1 crimson hyphae
```
Dawniej zle ilosci w przegranych grach: {'dark oak fence': 3}; wyniki dawniej: {'none': {'ok': False, 'zle': 3}, 'placebo': {'ok': False, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 stone bricks using 6 stone' was answered 'Could not find a valid recipe for stone bricks'.
Later in that game the command 'craft 4 stone bricks using 4 stone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/mossy_stone_brick_stairs (none), kroki 14 i 27; przepis `craft 4 stone bricks using 4 stone`; plecak przy zlym poleceniu: {'stone': 6, 'vine': 1}

## 69. Cel: pink bed

Przepisy pokazane w nowym zadaniu:
```
craft 1 stone pressure plate using 2 stone
craft 1 pink wool using 1 pink dye, 1 white wool
craft 1 white wool using 4 string
craft 1 orange bed using 3 acacia planks, 3 orange wool
craft 1 pink bed using 3 acacia planks, 3 pink wool
craft 1 target using 1 hay block, 4 redstone
craft 4 acacia planks using 1 acacia log
craft 2 pink dye using 1 peony
craft 3 oak fence using 4 oak planks, 2 stick
```
Dawniej zle ilosci w przegranych grach: {'pink dye': 7}; wyniki dawniej: {'none': {'ok': False, 'zle': 0}, 'placebo': {'ok': False, 'zle': 7}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 mossy cobblestone wall using 6 mossy cobblestone' was answered 'Could not find a valid recipe for mossy cobblestone wall'.
Later in that game the command 'craft 6 mossy cobblestone wall using 6 mossy cobblestone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/mossy_cobblestone_wall (none), kroki 9 i 35; przepis `craft 6 mossy cobblestone wall using 6 mossy cobblestone`; plecak przy zlym poleceniu: {'mossy cobblestone': 6}

## 70. Cel: dispenser

Przepisy pokazane w nowym zadaniu:
```
craft 1 stick using 2 bamboo
craft 3 fire charge using 1 blaze powder, 1 charcoal, 1 gunpowder
craft 6 polished blackstone wall using 6 polished blackstone
craft 1 bow using 3 stick, 3 string
craft 1 dispenser using 1 bow, 7 cobblestone, 1 redstone
craft 1 birch pressure plate using 2 birch planks
craft 3 crimson fence using 4 crimson planks, 2 stick
```
Dawniej zle ilosci w przegranych grach: {'stick': 27}; wyniki dawniej: {'none': {'ok': True, 'zle': 0}, 'placebo': {'ok': False, 'zle': 27}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 blackstone wall using 1 blackstone' was answered 'Could not find a valid recipe for blackstone wall'.
Later in that game the command 'craft 6 blackstone wall using 6 blackstone' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/blackstone_wall (placebo), kroki 4 i 23; przepis `craft 6 blackstone wall using 6 blackstone`; plecak przy zlym poleceniu: {'blackstone': 7}

## 71. Cel: end rod

Przepisy pokazane w nowym zadaniu:
```
craft 6 stone brick wall using 6 stone bricks
craft 4 end rod using 1 blaze rod, 1 popped chorus fruit
craft 1 iron axe using 3 iron ingot, 2 stick
craft 6 stone brick slab using 3 stone bricks
craft 1 red dye using 1 beetroot
```
Dawniej zle ilosci w przegranych grach: {'end rod': 66}; wyniki dawniej: {'none': {'ok': False, 'zle': 37}, 'placebo': {'ok': False, 'zle': 29}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 light blue carpet using 1 light blue wool' was answered 'Could not find a valid recipe for light blue carpet'.
Later in that game the command 'craft 3 light blue carpet using 2 light blue wool' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/light_blue_carpet (none), kroki 23 i 36; przepis `craft 3 light blue carpet using 2 light blue wool`; plecak przy zlym poleceniu: {'light blue wool': 2, 'light blue dye': 1, 'blue orchid': 1}

## 72. Cel: polished granite stairs

Przepisy pokazane w nowym zadaniu:
```
craft 4 polished granite stairs using 6 polished granite
craft 1 iron trapdoor using 4 iron ingot
craft 4 spruce stairs using 6 spruce planks
craft 1 black bed using 3 acacia planks, 3 black wool
craft 1 granite using 1 diorite, 1 quartz
craft 4 polished granite using 4 granite
craft 1 snow block using 4 snowball
craft 2 diorite using 2 cobblestone, 2 quartz
```
Dawniej zle ilosci w przegranych grach: {'polished granite': 14}; wyniki dawniej: {'none': {'ok': False, 'zle': 0}, 'placebo': {'ok': False, 'zle': 14}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 pink dye using 6 peony' was answered 'Could not find a valid recipe for pink dye'.
Later in that game the command 'craft 6 pink dye using 3 peony' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/pink_banner (placebo), kroki 23 i 25; przepis `craft 2 pink dye using 1 peony`; plecak przy zlym poleceniu: {'string': 52, 'peony': 8, 'bamboo': 2, 'white wool': 4}

## 73. Cel: yellow stained glass pane

Przepisy pokazane w nowym zadaniu:
```
craft 1 magenta wool using 1 magenta dye, 1 white wool
craft 4 dark oak stairs using 6 dark oak planks
craft 8 brown stained glass pane using 1 brown dye, 8 glass pane
craft 16 glass pane using 6 glass
craft 6 mossy stone brick wall using 6 mossy stone bricks
craft 1 yellow dye using 1 dandelion
craft 8 yellow stained glass pane using 8 glass pane, 1 yellow dye
```
Dawniej zle ilosci w przegranych grach: {'yellow stained glass pane': 17, 'glass pane': 15}; wyniki dawniej: {'none': {'ok': False, 'zle': 32}, 'placebo': {'ok': True, 'zle': 1}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 spruce trapdoor using 6 spruce planks' was answered 'Could not find a valid recipe for spruce trapdoor'.
Later in that game the command 'craft 2 spruce trapdoor using 6 spruce planks' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/spruce_trapdoor (none), kroki 17 i 19; przepis `craft 2 spruce trapdoor using 6 spruce planks`; plecak przy zlym poleceniu: {'spruce log': 6, 'spruce planks': 16}

## 74. Cel: magenta carpet

Przepisy pokazane w nowym zadaniu:
```
craft 8 brown concrete powder using 1 brown dye, 4 gravel, 4 sand
craft 1 golden pickaxe using 3 gold ingot, 2 stick
craft 3 magenta carpet using 2 magenta wool
craft 1 white wool using 4 string
craft 1 magenta dye using 1 allium
craft 1 stone hoe using 2 blackstone, 2 stick
craft 16 rail using 6 iron ingot, 1 stick
craft 1 magenta wool using 1 magenta dye, 1 white wool
```
Dawniej zle ilosci w przegranych grach: {'magenta carpet': 14}; wyniki dawniej: {'none': {'ok': True, 'zle': 0}, 'placebo': {'ok': False, 'zle': 14}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 glass pane using 6 glass' was answered 'Could not find a valid recipe for glass pane'.
Later in that game the command 'craft 16 glass pane using 6 glass' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/light_blue_stained_glass_pane (none), kroki 5 i 48; przepis `craft 16 glass pane using 6 glass`; plecak przy zlym poleceniu: {'light blue dye': 1, 'glass': 6}

## 75. Cel: polished diorite slab

Przepisy pokazane w nowym zadaniu:
```
craft 6 cut sandstone slab using 3 cut sandstone
craft 1 mushroom stew using 1 bowl, 1 brown mushroom, 1 red mushroom
craft 1 end crystal using 1 ender eye, 1 ghast tear, 7 glass
craft 2 diorite using 2 cobblestone, 2 quartz
craft 6 polished diorite slab using 3 polished diorite
craft 4 polished diorite using 4 diorite
craft 6 andesite wall using 6 andesite
```
Dawniej zle ilosci w przegranych grach: {'diorite': 21, 'polished diorite slab': 2, 'polished diorite': 1}; wyniki dawniej: {'none': {'ok': False, 'zle': 23}, 'placebo': {'ok': False, 'zle': 1}}

Notatka:
```
Note from an earlier game:
The command 'craft 1 light blue carpet using 1 light blue wool' was answered 'Could not find a valid recipe for light blue carpet'.
Later in that game the command 'craft 3 light blue carpet using 2 light blue wool' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/light_blue_carpet (none), kroki 23 i 36; przepis `craft 3 light blue carpet using 2 light blue wool`; plecak przy zlym poleceniu: {'light blue wool': 2, 'light blue dye': 1, 'blue orchid': 1}

## 76. Cel: prismarine brick slab

Przepisy pokazane w nowym zadaniu:
```
craft 1 iron hoe using 2 iron ingot, 2 stick
craft 1 leather chestplate using 8 leather
craft 6 prismarine brick slab using 3 prismarine bricks
craft 1 magenta wool using 1 magenta dye, 1 white wool
craft 1 prismarine bricks using 9 prismarine shard
craft 4 acacia stairs using 6 acacia planks
```
Dawniej zle ilosci w przegranych grach: {'prismarine brick slab': 18}; wyniki dawniej: {'none': {'ok': False, 'zle': 18}, 'placebo': {'ok': True, 'zle': 0}}

Notatka:
```
Note from an earlier game:
The command 'craft 6 jungle planks using 2 jungle log' was answered 'Could not find a valid recipe for jungle planks'.
Later in that game the command 'craft 8 jungle planks using 2 jungle log' worked.
(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)
```
Zrodlo: textcraft/jungle_door (none), kroki 3 i 4; przepis `craft 4 jungle planks using 1 jungle log`; plecak przy zlym poleceniu: {'jungle log': 2}
