# MIMIC Patch Notes

Newest first. Each version has the same sections: Overview, New, Rules,
Changes, Fixes and Known issues.

---

## v8.0 · "Behind the Screen" · 16 December 2026

### Overview

A DM screen, on desktop: one for each campaign folder, with the party's
characters, initiative, monsters from the Bestiary and the encounter's
difficulty, a map builder with a 3D view and a second window for the
players, notes in sections with a quest board, a browser for every book,
and a Tools tab of things to roll up and work out. Ctrl+K searches all of
it. It's a game master's tool: the character sheet works as it did.

### New

- **The DM screen** (desktop): **Run a game** on the start screen opens
  the campaign you ran last, or asks which; **DM screen** before a
  campaign folder's name opens that one. The party is the characters in
  the folder. Players send theirs as exported `.json` files and
  **Import → Character…** (Ctrl+I) puts them there; a newer file of one
  already there (a level-up) replaces it, keeping its damage and
  conditions. What the DM tracks is kept in a file of its own, one per
  campaign in `Documents/MIMIC/Maps`, never in the players' characters.
- **The pages:** Map first and biggest, then Party, Notes and Tools; the
  books along the right under BOOKS. The DM screen opens on the map.
- **Party tab:** Players, Enemies and Allies as tabs that scroll.
  - **A player's card:** hit points (damage, healing and temporary hit
    points), AC, spell save DC, passive Perception, Insight and
    Investigation, conditions and timers.
  - **A monster's card** is sized by its chess piece: a king or queen
    gets the whole stat block, a rook or bishop half, a knight or pawn a
    line. **Open** shows any card's full stat block. Monsters of one
    kind share a card, with a hit point row for each.
  - **Recharge:** a "Recharge 5–6" action has a chip. Press it when the
    monster uses it; at the start of its next turn the d6 is rolled for
    you and the initiative tells you whether it's back.
  - **Timers:** for a spell or effect, in rounds, on a creature, and held
    by its caster when it needs concentration. It counts down on the
    holder's turn and ends itself; dropping concentration ends what it
    held.
- **Initiative:** add monsters from the Bestiary (Ctrl+M) with how many,
  type the players' initiative and roll the monsters', and step through
  turns (Ctrl+Right, Ctrl+Left). Each row shows the creature's piece or
  portrait, a flame when a recharge is spent and an hourglass when a
  timer is on it.
  Clicking a row shows its card; double-clicking opens its stat block.
  At the start of a turn the screen says what came back and what ends.
- **Encounter difficulty**, by the 2014 Dungeon Master's Guide: the
  party's XP thresholds against the monsters' XP and the multiplier for
  how many there are.
- **Maps:** a start screen of your maps in categories (Dungeons,
  Wilderness, Towns, and your own) with a picture of each; **New**,
  **Duplicate** and **Open**. The editor is laid out like Word: a quick
  row, then the Build, Dress, Play, View and Map tabs, with big and small
  buttons that fold up as the window narrows, and an optional side bar.
  - **Build:** rooms, walls, doors that snap onto walls, stairs and
    slopes, and floors for storeys and cellars. A map picture
    (**Import → Map (2D)…**) goes underneath to line up and trace, and
    the trace snaps gently to walls already drawn. The grid grows to fit
    what you draw.
  - **Dress:** ground looks (stone, planks, sand, grass, dirt…), water,
    mud, lava and other hazards, shapes (crates, pillars, domes,
    spheres, cones…), trees, and ready-made scenery: trees, rocks,
    cliffs, camps, fences and docks. Lights of several brightnesses and
    darkness; their rings stop at walls, and each has an on/off switch.
  - **Play:** the party as checkers and monsters as chess pieces, by
    size. Select several (Ctrl+click or drag a box) to move them, copy
    and paste. A piece's panel has its hit points (maximum, current and
    temporary), conditions and size. Pieces go up and down stairs.
  - **Spell areas:** spheres, cubes, cones, lines and walls, with ready
    ones for common spells. They aim in 5-degree steps. **Saves and
    damage** lists every creature caught: roll its save or type the
    player's, against your DC, then deal the damage, halved on a save,
    with each creature's resistances, immunities and vulnerabilities.
  - **Wall of Fire** drags from point to point, up to 60 ft, a foot thick
    and one square deep. It follows the grid lines by default, stepping
    round where it goes slantwise (**Follow the grid** turns that off),
    and stops at the first wall, closed door or window in its way
    (**Through walls** puts it through them). Pick its hot side: the
    10 ft beyond it is shaded and the creatures there are listed, and
    when one ends its turn there or inside the wall, the initiative says
    5d8 fire. It can be a ring instead, up to 20 ft across, hot inside
    or out. Nobody sees through it, and it gives light (bright 10 ft, dim
    10 ft more; **Gives light** turns it off). Click anywhere along it to
    pick it.
  - **Moving:** pick a creature and point at a square: its way there
    shows, round walls, closed doors, cliffs, scenery and shapes, and the
    other side's creatures (its own side it passes through), and how far
    it is (diagonals 5 ft; difficult ground, water, mud and ice 10). Click and it slides
    there. Its card counts how far it's moved this turn beside its speed;
    nothing stops it going further (a Dash, Haste). Dragging still moves
    a piece anywhere without counting.
  - **A creature's card:** click one on the map and a card beside it
    shows its hit points (bloodied or down), its conditions, what it's
    concentrating on, the timers on it, what it's spent and the light it
    carries; hovering it shows the same. On stairs, the card has a button
    up or down them (Page Up or Page Down does it too).
  - **Names on the map** no longer cover each other or the stairs' signs:
    each goes below, above or beside its piece, shortened ("Gob 6") where
    it's crowded.
- **Concentration:** when something holding a spell takes damage, the
  initiative reminds you of its Constitution save (DC 10, or half the
  damage if that's more); at 0 hit points the spell ends.
  - **Hints:** marks paint squares for you alone or for the players too;
    twinkles put a glint on the players' map to show where to look.
  - **View:** the time of day (Day, Dusk or Night), line of sight and
    darkvision, the map through one creature's eyes, and 2D or 3D
    (Ctrl+3). The 3D view has real light from every light, with walls
    casting shadows, and falls back to 2D on a computer that can't show
    it.
- **The players' window:** a second window for a screen the players can
  see, with fog of war and what the party can see from where they
  stand. Nothing reaches it until you press **Show players**
  (Ctrl+Enter), so you can change things first. It can show the turn
  order (names, or names and who's bloodied) with each one's portrait or
  piece, and spell areas when you choose. Alt+click pings a spot on both.
- **Notes**, in sections: Sessions, NPCs, Enemies, Places, Quests, Loot,
  House rules and Loose ends, plus your own. A note can link to a player,
  a monster, a map, another note or anything in the books.
  - **The quest board:** Quests as Open, Active, Done and Failed columns.
    Drag a quest between them; each shows its reward and links, and the
    bin deletes it.
- **Browsers**, a tab each: Spells, Monsters, Items, Feats, Rules,
  Traps, Tables and Lore. Rules has the conditions, the common rules and
  the variant rules; Traps has traps, hazards and objects; Tables has
  1,932 tables, rolled for you where there's a die; Lore has deities,
  cults and boons. A spell's area goes straight onto the map, and a
  monster into the fight.
- **Tools tab:** roll up loot, an encounter, names, a shop, a tavern, the
  weather or an adventure hook; work out travel, falling and jumping,
  carrying, coins, dice and encounter difficulty.
- **Search** (Ctrl+K, or **Search…** in the top bar): who's in the
  fight, your notes and maps first, then every book. The arrow keys and
  Enter, or a click, take you there. Before you type, it shows what you
  opened lately, whose turn it is and who's next, and the notes changed
  last.
- **Run a game** on the start screen, and **DM screen** before each
  campaign folder's name, both in gold.

- **A MIMIC folder in Documents** with two folders in it: Characters
  for your characters, and Maps for the DM screen's maps, notes and
  fights. Whenever MIMIC finds the old `Documents/MIMIC Characters`
  folder it moves what's in it across (the DM Screens folder into Maps)
  and removes it once it's empty. A file that's in both places is never
  lost: the newer stays, the other goes in an `Older copies` folder. If
  Settings → Character Folder was the old folder, it's the new one now.

### Changes

- Number boxes are centred, in one style, across the app, and a ticked
  check box shows a tick.
- Drop-down lists on the DM screen open to their full length (they
  showed one line at a time).
- After the old folder is moved, MIMIC says once where everything is
  now, and if any older copies were kept.
- The DM screen fits a 1280-pixel-wide screen: the map's ribbon folds
  its buttons up, the enemy cards go into one column, and the Tools
  tab's choices wrap, with each tool's Roll button at the top right.
- The shortcuts list (Reference → Shortcuts) has the DM screen's keys.

### Known issues

- The DM screen is desktop only.
- The 2024 rules aren't supported.

---

## v7.1 · "Picture This" · 15 December 2026

### Overview

Your own picture on the sheet, search across everything, spell cards to
print, and a summary of the session for your notes. On desktop and
Android.

### New

- **Your picture:** click the round portrait beside your name at the top
  of the sheet (tap it on Android) to use a picture of your own, then
  drag and zoom it into the circle. Without one, it's your class's
  emblem.
- **Search everything:** Ctrl+K on desktop, or the search box at the top
  of the Android menu, finds any spell, action, item, feature, feat,
  condition, creature or page by name, yours first, and says where it
  lives. Enter or a tap goes there; the magnifying glass shows its
  details.
- **Spell cards** (Export → Spell cards; on Android, Save & Export →
  Spell cards): a PDF of cards to print and cut out: the spells you can
  cast now, every spell you know, or your ★ favourites, nine playing
  cards or four index cards to a page. Each card has the casting time,
  range, components and duration, what it does, what a higher slot
  adds, and if you like your own save DC, attack and damage, with a bar
  in your class's colour. **Save ink** prints them white with black
  lines.
- **Session summary:** on one of your Notes pages, **Session summary**
  (beside **+ New entry**) lists what happened since you opened the
  character, the last summary or the last long rest: damage and healing,
  spells cast, items used up, what you gained and rests, and your rolls
  if you want them. Untick what you don't want and it goes under
  today's heading, as text you can edit.

### Known issues

- The 2024 rules aren't supported.

---

## v7.0 · "Call of the Wild" · 17 November 2026

### Overview

A Bestiary of 2,754 creatures, used by Wild Shape, Polymorph, summons,
mounts and steeds, with your own creatures on a page of their own. A
rebuilt Combat page, flasks and explosives to throw, upcast spells that
ask which slot to use, and magic armor that counts as the armor it's made
from. The app icon and startup animation take your theme's colours, and
there are six new light themes.

### New

- **The Bestiary** (Tools → Bestiary or Ctrl+B on desktop, the menu on
  Android): every creature with its whole stat block, legendary and lair
  actions included. Search by name or type, and filter by type, size,
  challenge rating and how it moves. Monsters of the Multiverse reprints
  are marked (MPMM).
- **Creatures page:** every stat block of yours in one place, in groups
  you open and close: Mounts, Companions, Familiars, Summons, Wild Shape,
  Vehicles and Other. Beside them is the Bestiary: press Add on any
  creature (a pet, a hireling, one your DM gave you) and pick its group.
  Its Mounts & Vehicles tab adds a mount or a vehicle. Each creature is a
  slim card with its AC and speed, and HP you count down and back up,
  opening to its whole stat block. Right-click one (press and hold on
  Android) to move it to another group, set its max HP or remove it (on
  desktop, the Creatures tab, Ctrl+Shift+B).
- **Wild Shape:** every beast in the Bestiary is a form, 263 with the Moon
  druid's elementals (it was 185). A form from an older save still opens.
- **Polymorph, True Polymorph and Shapechange:** pick the creature, within
  the spell's limits. On you, your sheet becomes it, as with Wild Shape:
  its scores, AC, hit points, attacks, actions and traits. Polymorph
  replaces your mind too; Shapechange keeps it. Cast on someone else, the
  spell goes in your Effects with the creature you chose, and they add it
  from their own Effects tab. You change back when the spell ends or the
  form drops to 0 hit points.
- **Summons:** the Conjure spells, Animate Dead, Create Undead, Danse
  Macabre, Find Familiar, Giant Insect and the demon and devil spells ask
  which creature and how many, within the spell's limits at its level. So
  do the Figurines of Wondrous Power, the Bag of Tricks, the Horn of
  Valhalla and the elemental bowls and braziers. Summon Beast, Summon Fey
  and the other spirit spells ask the form, and the spirit's numbers are
  the spell's at that level, with your spell attack bonus and save DC
  in its attacks. Each creature has its own hit points, and one held by
  concentration goes when it ends.
- **Familiars:** a beast familiar asks whether it's a celestial, a fey or
  a fiend, and its card says what a familiar can do: no attacks (Pact of
  the Chain lets it attack with its reaction), telepathy, seeing through
  its senses, delivering touch spells.
- **Steeds:** casting Find Steed or Find Greater Steed asks the form and
  whether it's a celestial, a fey or a fiend, and puts the steed in
  Mounts, one at a time. A steed of INT 5 or lower has INT 6, and it
  understands one language you speak.
- **Pick the slot:** a spell that does more from a higher slot (Cure
  Wounds, Aid, Fireball, a smite...) asks which slot when more than one
  level is free, and says what the higher slot adds. Other spells use the
  lowest free slot.
- **Temporary hit points from spells:** False Life and Armor of Agathys
  give theirs when cast, at the slot's level. Armor of Agathys says its
  cold damage, and ends when the hit points are gone.
- **Effects at their level:** the Effects tab says the level ("Magic
  Weapon · 4th level") and what it does at that level. Adding an ally's
  Aid, Magic Weapon or Elemental Weapon asks the level.
- **91 more magic items,** 1,374 in all: the Ioun stones of knowledge, the
  Stones of Creation, Infernal Plate Armor, the Silver Sword, the
  archdevils' weapons, Gauntlets of Rage and more. Items with no rarity in
  the book are listed as Unknown, with their own filter.
- **The Overview page:** abilities and saving throws, skills, senses and
  proficiencies on one page, in place of Abilities and Proficiencies. Each
  ability is its score with two rows under it, its check and its save,
  each clicked (tapped) to roll; the skills sit in two columns.
- **Every sense:** darkvision, Devil's Sight, blindsight, tremorsense,
  truesight, See Invisibility, Witch Sight, Ghostly Gaze and Umbral Sight,
  each with its range and where it's from. One another covers (darkvision
  beside Devil's Sight) stays listed, greyed.
- **Two of the same weapon:** a second dagger can go in your other hand
  (any two light weapons, or any one-handed pair with Dual Wielder).
- **Reference:** beside Settings (in the menu on Android), what each book
  code (PHB, XGE, MPMM...) stands for, and on desktop every keyboard
  shortcut.
- **Change a class:** the ⋯ beside a class on the Choices tab changes it
  for another at the same level (its subclass and choices are asked
  afresh), or removes it. Removing is greyed for your only class.
- **The Notes page:** a list of pages down the side (on Android,
  a list to tap through): Character, Backstory, then your own pages in
  groups you open and close, name and make. Character has your
  appearance, your background, and your personality traits, ideals, bonds
  and flaws, each with **Suggestions** from your background's tables (95
  backgrounds) and a roll of its die. **New entry** starts a page's notes
  for today with the date (and the session's number on a session log).
  Drag a page onto a group to move it (press and hold → Move to on
  Android); right-click for a new page or group, or to rename or remove
  one.
- **The Features page:** sections for your race, background,
  feats, each kind of gift your DM gave (Supernatural Gifts, Dark Gifts,
  Character Secrets) and each class on its own. Your race and each class
  run down a timeline by level: what you have now, with the next level's
  features shown faded. A race trait that comes later (an aasimar's
  Radiant Soul at 3rd level, a tiefling's spells at 3rd and 5th) sits at
  the level it starts. A feat says where it came from ("Sorcerer level
  4", "Variant Human", "Given by the DM"). Click (or tap) a feature to
  read all of it; a feature you choose for (Metamagic, invocations,
  maneuvers, a fighting style, infusions, blood curses...) opens to your
  picks and what each does. Tags show its uses left and whether it's an
  action, bonus action or reaction. Chips at the top keep to one section.
  The DM's feat and gift browser is folded at the foot of the page.
- **Drag to add:** drag an item from the Equipment or Magic Items browser
  onto your inventory, or a creature from the Bestiary (or a mount or
  vehicle) onto your creatures. Dropped on a group, a creature goes in it.
- **A sound for every creature** in the immersive spell names: each Wild
  Shape form has its own, and any other creature its family's (dragons
  roar, liches cackle, golems clank).
- **A new Combat page** (both apps):
  - **Death saves** run as one flat line across the top at 0 HP: what it
    means now, then your successes and failures. Tap a dot to fill it.
  - **Hit Points** are four tiles (AC, Temp, Max, Current), with how much
    over Damage and Heal. While hasted, AC says "+2 Haste".
  - **Defences, Conditions and Effects** share one card, Defences first.
    Vulnerabilities, Resistances and Immunities are always listed, three
    to a row, or "None".
  - **Attacks left:** beside Initiative and Speed, a dot for each attack
    your Attack action makes. Each attack takes one off, and New Turn
    fills them again. Haste's extra action makes one.
  - **Weapons:** each row shows the hand it's in and what it costs
    (Action or Bonus action). Its to-hit is the roll button ("+7"). The off
    hand's row shows its own damage.
- **Ready to throw** (both apps): mark flasks and explosives you carry as
  ready in the Loadout (desktop: also right-click one in your inventory).
  They're listed on the Combat page under your weapons, each with its
  count and its roll. Throwing one opens the same popup as a weapon's
  attack: a flask rolls to hit, an explosive shows its save DC and
  damage. A throw you go through with uses one up.
- **The app icon in your theme's colours** (both apps). On desktop: the
  window and taskbar icon, and on Windows any pins and desktop shortcuts
  to MIMIC.exe, which follow the menu's theme. On Android: the launcher
  icon, in the menu's theme, changed when you leave the app. Obsidian
  keeps the original icon; Blood Moon's die is red.
- **Six new light themes:** Tinker's Bench, Marble Sanctum, Amethyst
  Grotto, Sulphur Springs, Pearl Shallows and Cloud Giant's Keep. Each
  dark theme now has a light theme with the same die colour.
- **Five light themes' accent colour changed to match their die:** Arcane
  Scroll (amber), Sunlit Meadow (olive), Elven Grove (green), Desert Oasis
  (rust) and Harvest Gold (amber). They were blue or purple. All still
  meet WCAG AA.
- **Explosives from the Dungeon Master's Guide:** Bomb, Dynamite,
  Fragmentation Grenade and Smoke Grenade.
- **The startup animation in your theme** (desktop): the mimic chest is
  drawn in the menu theme's colours, inside a rounded border, and holds on
  the name for a moment before the app opens. The still image shown while
  the .exe unpacks is its first frame. The splash doesn't take focus or
  stay on top of other windows, and it fades out when the app opens.

### Rules

- A Rogue picks its four skills from the Rogue's list of eleven, not any
  skill.
- A Half-Elf's two +1s go on abilities other than Charisma.
- Magic armor is the armor it's made from: Dwarven Plate is plate (AC 18
  and its +2), Elven Chain a chain shirt. An item that can be any armor
  (+1 Armor, Armor of Fire Resistance...) asks which, as Flame Tongue asks
  which sword.
  - *Before, magic armor counted as no armor at all.*
- Ioun stones of knowledge give the skill's proficiency, or +1 if you
  already have it. Vulnerabilities (Infernal Plate Armor, the Canian Fork)
  are tracked and shown.
- Gauntlets of Rage start their fury after a melee weapon attack, hit or
  miss, once per short or long rest: 1 minute, immune to charmed and
  frightened, and each hit gives back 2d8 hit points. The True-Ice
  dagger's +3 AC only counts while it's in your off hand.
- Item uses that come back on a rest rather than at dawn (the Knife of
  Stolen Resistance, the Ring of Treachery, the True-Ice Shards'
  Sub-Zero) come back on that rest, and the card says when.
- Aid raises your hit point maximum and current hit points by 5, and 5
  more for each slot level above 2nd. The maximum goes back down when it
  ends.
  - *Before, you had to add it to your maximum yourself.*

### Changes

- **Pop-ups in your theme (desktop):** naming a page or group, "are you
  sure?", how many to add, picking a class and the other questions open
  beside where you clicked, in the theme's colours, and always stay on
  the screen. A long message scrolls inside its pop-up. Long lists to pick
  from have a search box.
- **Button sizes (desktop):** the same size for the same kind of button on
  every page: chips and filters, buttons on a row (Cast on Combat and on
  Spells alike), action buttons and search rows. Some were drawn shorter
  or taller than they were meant to be.
- **Choices tab headings:** Auto-applied and Class features by level are
  cards with headings like Class & Level and Identity, and each class
  reads "Sorcerer 5 · Wild Magic".
- **Shorter tab names (desktop):** Inventory and Notes, which leaves room
  for Creatures. Android's Equipment is now Inventory too.
- **Save proficiency:** right-click a save on the Overview (press and hold
  on Android) to make it proficient or not, any save, as a skill's.
  **Reset** puts them back to what you're given.
- **No Tools menu (desktop):** the Dice Roller is the d20 beside Refresh,
  Rest has its button and the Bestiary the Creatures tab; their keys still
  work.
- **Choices tab:** Level Up and Level Down at the top, a row per class with
  its subclass, and your race, background and alignment each in a field
  of its own.
- **Right-click in a browser** (items, spells, creatures) for Add or Show
  details, the same in each. Adding a spell this way adds the one you
  clicked.
- **Tool details:** hover a tool on the Overview (tap it on Android) for
  what it's for.
- **ADV / DIS on skills:** a skill with advantage says ADV in green, one
  with disadvantage DIS in red (stealth in heavy armour), on Android too.
- **New character:** six steps, with a bar
  showing where you are. Races and backgrounds are searchable lists with
  their details beside them. Abilities are one card: pick a method,
  set each score and tap where your race's +1s go. A new **Spells &
  Choices** step asks what level 1 needs (a subclass, skills, Expertise,
  languages, tools) and lets you pick your starting spells; a skill you
  already have is greyed out, with where it's from on hover (press and
  hold on Android). Equipment shows each pick as A or B beside what
  you'll start with, and a **Summary** shows the whole character, with an
  edit button on each card, before you create it.
- **Pages in a new order:** Overview, Combat, Inventory, Spells,
  Creatures, Features, Notes, then Choices, the setting up and levelling
  up, last and out of the way during play (Ctrl+1 … Ctrl+8 follow it;
  the Android menu too).
- **Half and half:** Inventory, Spells and Creatures open with yours and
  the browser at the same width.
- **One way to add from a browser:** the Bestiary and Mounts & Vehicles
  lose the Add button on each row: choose a row and press Add Selected at
  the foot, as in the Inventory's and Spells' browsers (a double-click or
  right-click → Add still works).
- **Inventory:** what you carry is in tabs: **Loadout**,
  **Inventory**, and **Infusions** for an artificer (it was beside the
  browser).
  - **Loadout:** what's in your hands (main hand, off hand, armor), then
    a slot for each place you wear something: head, eyes, neck, cloak,
    hands, wrists, waist, feet and two rings. Each slot says what its
    item does; attuned items are purple, with your attunement slots
    counted at the top (six for a high-level artificer), and your AC is
    beside them. Click (or tap) a slot for what could go there instead (the old item
    back to your inventory), to read it, attune or swap hands; an empty
    one offers what you carry that fits.
    Right-click (press and hold on Android) takes it straight off, back
    to your inventory. A two-handed weapon fills both hands as one slot;
    a versatile one has a 1H / 2H toggle (the Combat page shows both
    damage dice either way). Putting on
    another pair of boots swaps them: the old pair goes back to your
    inventory (with two rings on, it asks which ring comes off). A light
    weapon taken up with both hands full asks whether it replaces your
    main-hand or off-hand weapon; with Dual Wielder, any one-handed
    weapon does.
  - **Tattoos:** magic tattoos have their own list, each with where it
    is (face, chest, back, an arm, a hand or a leg). You're asked where
    when you put one on, and can move it later.
  - **Inventory:** everything else, magic items you aren't using
    included, with a box to find something. Four daggers with one in
    hand are the dagger on the Loadout and Dagger ×3 here.
  - **Money and carrying** sit under all three, with a bar for what
    you carry against what you can.
- **Search long lists:** a question with many answers (a Polymorph's
  creature, a summon's) has a search box over it.
- **Infusions** sit beside the item browsers on desktop, and after
  Inventory in Android's menu.
- **Rest buttons in reach (Android):** Cancel and Take a Rest stay at the
  bottom of the rest screen while the cards scroll.
- **Popups in light themes (Android):** popups and the menu sit on a light
  veil in your theme's colour, so the page still shows behind them.

### Fixes

- **Desktop is faster:** opening a character and Refresh take under half
  as long, changing the theme about a sixth as long, and going back to the
  menu is near instant.
- **A character imported from a PDF has its choices made** (both apps):
  the skills, expertise, languages, tools, fighting style, feats and a
  High Elf's cantrip on the sheet now fill the choices they answer, so the
  Choices tab no longer shows them as 0/2. An ability score increase the
  sheet doesn't spell out shows as "In your scores (from the sheet)", and
  the scores stay as written. Tool and language names split over two
  lines on the sheet are read too.
- **The Dice Roller follows the theme** when you open a character with a
  different theme, or go back to the menu, on desktop. It kept the old
  theme's colours.
- **Action cards' source tags** no longer cut a word short ("Acid (via",
  "Brown Bea"): they show whole words, with the full name on hover.
- **Windows flashing when a character opens:** some feature cards, Loadout
  slots and choices briefly opened as tiny windows of their own while the
  sheet was being built. They no longer do.
- **New character, ability scores:** the score box showed only the
  modifier, not the score itself.

- Fixed 129 Bestiary creatures (the Alhoon, the Elemental Spirit…)
  listing their condition immunities as damage immunities, and the
  Tasha's spirits' text reading "summonSpellLevel".
- Fixed ticking a shield in the desktop inventory making it your worn
  armor. It's carried on your arm, as the Combat tab's shield.
- Fixed a Dwarf, Elf or other race with no subrace picked getting the
  first subrace's darkvision (a Duergar's or Drow's 120 ft).
- Fixed Umbral Sight not giving a Gloom Stalker darkvision.
- Fixed Heal freezing the window when pressed quickly (desktop). Each
  press now shows at once, and the rest of the sheet catches up when you
  stop.
- Fixed a Heal at full hit points wiping the Undo for the change before it.
- Fixed the off-hand attack using the damage of the weapon you'd just
  attacked with. It's the weapon in your other hand now, with its own
  damage.
- Fixed magic weapons ignoring how many you can hold: a two-handed one
  (a Silver Sword) puts the others away, as any weapon does.
- Fixed equipping a magic shield taking off your armor: it's carried as
  your shield now.
- Fixed a suit of magic armor in your pack adding to your AC. Only the
  armor you wear counts.
- Fixed the rest screen's buttons running off the bottom of the screen
  (Android).

### Known issues

- The 2024 rules aren't supported.

---

## v6.0 · "Keep Your Focus" · 13 November 2026

### Overview

Round counting for spells and features that last a minute, concentration
that ends when it should, and a concentration save that takes your own
roll. Unsaved changes are backed up, Damage and Heal can be undone, and
the start menu reopens your last character.

### New

- **Rounds left:** a spell of a minute or less counts its rounds once
  it's cast (Bless, Hold Person, a smite…), and so do Rage and the other
  one-minute class features. Each New Turn takes a round off and ends
  what has run out, and says so. Give any effect or condition a count
  with its hourglass: Poisoned for 3 rounds comes off by itself.
- **Your own roll on a concentration save:** when you take damage while
  concentrating, roll the save on the sheet or type in the number on your
  own d20. Your bonus and everything that applies is added either way.
- **Continue:** the start menu opens the character you played last with
  one button. The rest are listed newest first, each with its race, class
  and when you last played it, and a search box appears once there are
  more than five.
- **Undo for Damage and Heal:** **Undo** on the Hit Points card restores
  your hit points, temp HP, death saves and any concentration you lost.
  The YOU DIED screen has it too.
- **Unsaved changes:** closing the window, opening another
  character, starting a new one or importing a PDF asks first (desktop).
  While you have unsaved changes, both apps keep a backup next to the
  save and offer it back if the app ends before you've saved.
- **Find a feature:** the Features page has a search box that looks in
  each feature's name and in what it does. Click a feature to read it
  (desktop), or tap it (Android).
  - *Before, Android had no way to read what a feature did.*
- **At a Glance (Android):** the Abilities screen shows what desktop's
  Derived Stats do: proficiency bonus, speed, senses, your passive scores,
  attacks per action and carrying capacity.
- **Cast from your spell list (desktop):** every spell on My Spells has
  its own Cast button, and a star that pins it to the Combat tab.

### Rules

- Concentration ends on its own when you're incapacitated, paralyzed,
  petrified, stunned or unconscious (asleep too), raging, or at 0 hit
  points, and the sheet says why.
  - *Before, only a failed save or dropping to 0 by
    damage ended it. A stunned wizard kept their Hold Person.*
- 89 spells you concentrate on (Bless, Entangle, the summons…) now have
  their real duration, from a round to a day.
  - *They were listed as Instantaneous.*

### Changes

- **Rounds on the concentration line:** "Concentrating: Bless · 9 rounds
  left", on the Combat and Spells pages.
- **Uses that depend on an ability** show your number, then the rule:
  "Bardic Inspiration (d6, 3/Long Rest (CHA/LR))".
- **Keys (desktop):** Ctrl+1 to Ctrl+9 jump to a tab, and Ctrl+F puts the
  cursor in the search box of the tab you're on.
- **Icons in the menu (Android):** every screen in the drawer has the
  same icon as its desktop tab.
- **Pages that use the width (desktop):** Skills go into two columns on a
  wide window, Abilities spread across the page, and a spell takes one
  short row unless its details need a second. The Gear page gives your
  inventory more room, and its dividers have a grip.
- **Passive Investigation and Insight** sit beside Passive Perception on
  both apps.
- **The window title (desktop)** says whose sheet is open, with a dot when
  there's something unsaved.
- **Chosen options on the Features page** (Metamagic, invocations,
  infusions…) open to what each one does, under larger group headings.

### Fixes

- Fixed a Bard's and a Sorcerer's Spellcasting feature showing the
  Paladin's text, and a Druid's and a Ranger's showing the Cleric's.
- Fixed Blade Ward doing nothing: casting it (or an earth genasi's Merge
  with Stone) gives resistance to bludgeoning, piercing and slashing
  through your next turn. Shield now adds its +5 AC until your next turn.
- Fixed Android warning about unsaved changes every time you went Home,
  even when nothing had changed.
- Fixed Android's start menu deleting a character on one tap, and Open in
  Save & Export leaving you on the old character's screen and theme.
- Fixed Android listing a subrace's ability score bonuses as features.
- Fixed Save being refused as "name already used" after Refresh, and the
  sheet forgetting its unsaved changes after a theme or text size change
  (desktop).
- Fixed the white marks between the sheet's tabs, and the tab names no
  longer shortening once an Artificer gained the Infusions tab (desktop).
- Fixed the "Extra Attacks" box showing 1 for a character with none. It's
  the attacks one Attack action makes, and is now labelled so.

### Known issues

- The 2024 rules aren't supported.

---

## v5.0 · "Catch Your Breath" · 5 November 2026

### Overview

Spell learning and level-up spell swaps, a roll history, a simpler Combat
page, one Rest dialog that covers everything a rest allows, and readable
contrast in every theme.

### New

- **Spells to Learn:** a card on the Choices tab shows the spells and
  cantrips each class can still learn. The Choices and Spells tabs pulse
  until you've picked them.
- **Level-up spell swaps:** Bards, Sorcerers, Warlocks, Rangers, Eldritch
  Knights and Arcane Tricksters can trade a spell when they level up.
  Wizards add two free spells to their spellbook.
- **Spell Resources:** Sorcery Points, Arcane Ward, Bardic Inspiration,
  Channel Divinity, Portent and your free casts sit on the Spells page,
  next to your slots.
- **Roll history:** every roll the sheet makes (checks, saves, initiative,
  attacks and whether they hit, hit dice, what your actions roll,
  potions) is saved with your character.
- **A new Dice Roller:** pick dice or type them (2d6 + 1d4 + 3, or 4d6kh3
  for an ability score), add one of your bonuses, take advantage or
  disadvantage on a d20, and tap a roll in the history to roll it again.
- **One Rest dialog:** one button (desktop) and one menu entry (Android). Pick a
  short or long rest, see what it gives back, choose the hit dice to
  spend, and change what that rest lets you (prepared spells, your pact
  weapon…).
- **Help on a rest:** tick what else a rest gives you (Song of Rest, a
  Chef's food, Celestial Resilience, Tireless) and what your party gives
  you (a bard's song, a chef's food, an ally's Inspiring Leader).
- **Everything a rest allows:** short and long rests list what else your
  class, feats, race and magic items let you do on them, plus attuning to
  an item or identifying one.
- **Health bar:** the menu bar (desktop) and the top bar (Android) fill
  with your hit points, temp HP after them, and turn amber then red as
  they drop. You can turn it off in Settings.
- **Metamagic on Android:** the Spells screen has the Metamagic card: tick
  what's for your next cast and spend the points.

### Rules

- Eldritch Knights and Arcane Tricksters are only offered spells from their
  own schools of magic, plus their picks from any school.
  - *That's how the book has it. Until now they were offered
    every Wizard spell.*
- Grapple and Shove are a contested Athletics check in place of one of
  your attacks.
  - *The sheet had the 2024 version, a saving throw.*
- A Circle of the Land druid's Natural Recovery picks the spell slots to
  get back on a short rest, the same as a Wizard's Arcane Recovery.
- Hit Dice follow a Periapt of Wound Closure (twice the hit points) and a
  verdan's Black Blood Healing (a 1 or 2 is rolled again).

### Changes

- **Contrast:** every theme meets WCAG AA contrast, coloured text
  included.
- **Combat page layout:** AC sits with your hit points, Initiative and
  Speed have their own card, and the turn tracker sits beside your
  actions (desktop).
- **Conditions and effects** share one card, a tab each. Hover a condition
  for what it does and right-click it to take it off (desktop), or press
  and hold it (Android).
- **Actions in order:** your own come first, then the basic ones everyone
  has, then the optional rules.
- **Top bar (desktop):** your name is on the menu bar,
  Proficiency Bonus and Rest are up top on every page, and the tabs fill
  the width.
- **More room on the Spells page (desktop):** each Metamagic option shows
  what it does, and the side column scrolls when a multiclass caster's
  cards don't fit.
- **Immersive Health** only drains the colour near 0 hit points.

### Fixes

- Fixed the desktop level-up's spell swap and Versatility swaps being lost
  when the window closed.
- Fixed buttons turning green on hover, and some cards showing the wrong
  border colour.
- Fixed the death save circles being cut off.
- Fixed the desktop rest's hit dice leaving out Durable, Dwarven Fortitude
  and Vigor of the Hill Giant.
- Fixed the descriptions of Celestial Resilience (temporary hit points,
  half as many for your allies) and Deft Explorer's Tireless (a level of
  exhaustion off on a short rest).
- Fixed the actions list's item filter, which never found anything.
- Fixed the Metamagic card charging 1 sorcery point for every option:
  Quickened Spell costs 2, Heightened 3 and Twinned the spell's level.

### Known issues

- The 2024 rules aren't supported.

---

## v4.0 · "Roll for Initiative" · 3 November 2026

### Overview

Attacks, checks, saves and initiative roll from the sheet, every action
applies its effect, and filled-in PDF character sheets can be imported.

### New

- **Rolling from the sheet:** attacks, ability checks, saving throws and
  initiative roll on the sheet, listing everything you can add (Bardic
  Inspiration, Guidance, a superiority die…), paid for in one tap.
- **Before the roll:** cast Guidance or Resistance, take Inspiration or
  Tides of Chaos, or use a Portent roll, asked as you roll.
- **Tool checks:** every tool you carry and know how to use gets its own
  card.
- **Buffs from your party:** add the Bless or Bardic Inspiration someone
  gave you, and it counts on your rolls.
- **PDF import:** turn a filled-in official character sheet into a full
  character.
- **185 Wild Shape forms:** every beast up to CR 6 and the four elementals,
  each with its full stat block. Mounts come with theirs too.
- **Immersive Health and Exhaustion:** optional effects that drain the
  colour as you take damage and close in the edges as exhaustion builds.
- **DM-granted proficiencies:** add any weapon, armour, tool or language
  your DM hands out.

### Rules

- Every action, bonus action and reaction spends its cost and applies its
  effect, for every class.
- The Spell Browser only offers spells your classes can still learn,
  multiclassing included.
  - *Before, it was possible to learn more spells than the class allows.*
- A spell from your race or a feat uses its own ability, save DC and
  attack, and its free casts have their own counter.
- Races, backgrounds, spells and spell slots checked against the books.
  25 spells added (Healing Spirit, Summon Fiend, Tenser's Transformation…),
  4 that were listed twice under a shorter name and 11 playtest spells
  taken out: 521 spells.

### Changes

- **Items show their weight and value**, and the same item is one row
  with how many you have.
- **Items are used from the Actions page**, with everything else you can
  do on a turn. Spell scrolls hold their spell.
- **Level Down and Remove Class** take back everything that level or
  class brought. Level back up and you're asked again.
- **Characters live in Documents/MIMIC Characters**, and Settings →
  Character Folder changes where.
- **Duplicate Character** makes a copy to try a different build on.
- **An error log** to send in if anything goes wrong.

### Fixes

- Fixed a crash when changing a race's language.
- Fixed a crash when attacking with Sneak Attack.
- Fixed a crash when deleting an equipped weapon.
- Fixed crashes when using some actions.
- Fixed windows flashing up when loading or creating a character
  (desktop).
- Fixed the action list jumping to the bottom after pressing an action
  (desktop).

### Known issues

- The 2024 rules aren't supported.

---

## v3.0 · "Travelling Light" · 5 October 2026

### Overview

The Android app, using the same character files as desktop.

### New

- **Android app:** character creation, the full sheet, combat, levelling
  up, rests and the dice roller.
- **Shared save files:** the same character file opens on your phone and
  your computer.
- **New icon set:** 74 hand-drawn icons in your theme's colours, and a new
  d20 app icon.
- **Notes pages:** personality, backstory, and Campaign Notes split into
  pages of your own.
- **Auto-save** when you create a character, level up or down, or confirm
  a choice.
- **Export on both apps:** a character file to share or back up, a
  plain-text summary, or the filled-in official PDF sheet.

### Rules

- Aberrant Mind, Clockwork Soul and Lunar Sorcery sorcerers get their
  origin spells, always prepared.
- Surprised is a condition, with the book's rule: no moving, acting or
  reacting until your first turn ends.
- Items that guard against a damage type you pick (Ring and Armor of
  Resistance, Absorbing Tattoo, Orb of Shielding, Wyrmreaver Gauntlets)
  ask which.

### Changes

- **Inventory grouped by kind** (weapons, armour, magic items, consumables,
  tools and gear), with what's equipped first.
- **Items you use get their own icon:** tool kits, instruments,
  tinderboxes and torches, lanterns, flasks, healer's kits.
- **One Remove Page button** for your notes pages, in place of a close
  button on every tab.

### Fixes

- Fixed personality traits, backstory and campaign notes being wiped
  after saving or refreshing the sheet.
- Fixed the notes page tabs being sized like the sheet's main tabs.

### Known issues

- Tool checks can't be rolled from the sheet yet.
- The 2024 rules aren't supported.

---

## v2.0 · "By the Book" · 3 September 2026

### Overview

Subclass spells for every subclass, XP levelling, and export to the
official character sheet.

### New

- **XP levelling** as well as milestone. A big award carries you up more
  than one level.
- **PDF export:** print your character onto the official character sheet,
  or save a plain-text summary for your DM.
- **Previews** of what a level-up (hit points, spell slots, features) or a
  rest will give you, before you commit.
- **Ability checks** roll from the sheet, as skills and saves already did.
- **Component Restrictions:** an optional rule where Blinded, Gagged and
  Restrained block the spells that need what they take away. Gagged is a
  new condition.
- **14 new themes**, 26 in all.

### Rules

- Every subclass now gets its spells: every Cleric domain, every
  Warlock patron, and the Ranger conclaves and Druid circles that were
  missing them.
  - *Five Warlock patrons had no expanded spells at all.*
- Three missing spells added (Evard's Black Tentacles, Leomund's Secret
  Chest, Staggering Smite), and Thundering Smite renamed to Thunderous
  Smite: 511 spells.
- Multiclassing no longer gives the new class's saving throws.
- A githyanki's Astral Knowledge and an astral elf's Astral Trance give
  their skill and tool until the next long rest.

### Changes

- **Death saves** have their own card, with larger pips and a line saying
  where you stand.
- **One dialog for a long rest:** the preview and what you can change on
  the rest are together.
- **The Choices tab** is easier to read.

### Fixes

- Fixed rests not restoring Wild Shape and some other resources.
- Fixed combat toggles and concentration staying on after a rest.
- Fixed Twilight Domain clerics also getting the Light Domain's spells.
- Fixed Bardic Inspiration and other uses not growing when the ability
  behind them went up.
- Fixed an Artificer's Infused Items counter stuck at 1.
- Fixed three backgrounds with no way to pick their skill or tool.
- Fixed old choices staying behind after changing race, background or
  subclass.
- Fixed actions used from the Action tabs not applying their effect.

### Known issues

- Tool checks can't be rolled from the sheet yet.
- A few items that guard against a damage type of your choice don't ask
  which yet.
- The 2024 rules aren't supported.

---

## v1.0 · "Session Zero" · 20 August 2026

### Overview

The first version: a D&D 5e character creator and character sheet for
desktop.

### New

- **Step-by-step character creation:** race, ability scores (point buy,
  standard array or your own), background, class, spells and equipment.
- **The 2014 rules:** 84 races and a custom one, 14 classes with 127
  subclasses, 508 spells, 138 feats, 99 backgrounds and 1,283 magic items.
- **Levelling up and multiclassing**, with each level's choices.
- **A combat sheet** that tracks your HP, your turn, your resources, rests,
  death saves and conditions.
- **Spells, slots and concentration**, with a save prompt when you take
  damage.
- **Magic items and attunement**, with their effects working for over 99%
  of them.
- **Optional class features:** every invocation, maneuver, metamagic,
  fighting style and infusion.
- **A dice roller** with advantage, disadvantage and a history.

### Rules

- Conditions do what they say to your saves, attacks, checks and speed.
- Immunity wins over resistance to the same damage type.
- One leveled spell a turn, with Haste's extra action allowed.

### Changes

- **12 themes.**
- **Right-click a feature or trait** for everything it does.
- **Search** spells, feats, items and equipment.
- **Resizable panels** you can drag.

### Fixes

- None: this is the first version.

### Known issues

- Ability checks and tool checks can't be rolled from the sheet yet.
- Some subclasses don't get their spells prepared for them yet.
- The 2024 rules aren't supported.
