<!-- github-only -->
<p align="center">
  <img src="packaging/android/icon.png" width="112" alt="MIMIC's amber d20">
</p>
<!-- /github-only -->

<h1 align="center">MIMIC</h1>

<p align="center">
  <b>A D&D 5e character creator, character sheet and DM screen</b><br>
  for Windows, macOS, Linux and Android. Free, and works offline.
</p>

<!-- github-only -->
<p align="center">
  <img alt="Version 8.0.0" src="https://img.shields.io/badge/version-8.0.0-d4a820?style=for-the-badge">
  <img alt="Runs on Windows, macOS, Linux and Android" src="https://img.shields.io/badge/runs%20on-Windows%20%C2%B7%20macOS%20%C2%B7%20Linux%20%C2%B7%20Android-5b7af5?style=for-the-badge">
  <img alt="D&D 5e, 2014 rules" src="https://img.shields.io/badge/rules-D%26D%205e%20(2014)-d44040?style=for-the-badge">
  <img alt="Works offline" src="https://img.shields.io/badge/works-offline-18b28a?style=for-the-badge">
  <img alt="Built with Python and Qt 6" src="https://img.shields.io/badge/built%20with-Python%20%C2%B7%20Qt%206-8e50d8?style=for-the-badge">
</p>

<p align="center">
  <img src="docs/images/desktop-combat.png" width="72%" alt="The desktop app: a level 5 Sorcerer's Combat tab">
  <img src="docs/images/android-combat.png" width="22%" alt="The Android app: the same character's combat screen">
</p>

<p align="center">
  <a href="#get-started">Get started</a> ·
  <a href="#using-mimic">Using MIMIC</a> ·
  <a href="#whats-in-it">What's in it</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#project-layout">Project layout</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="CHANGELOG.md">Patch notes</a>
</p>
<!-- /github-only -->

MIMIC builds a character, levels it up and runs its sheet at the table,
on desktop or Android, from the same character file. It tracks spell
slots, uses and rests, and works out how features, items and conditions
change your numbers. You roll the damage, and your DM makes the calls.
On desktop, the DM has a screen of their own: the party, initiative, maps
with a window for the players, notes and every book.

<!-- github-only -->

| 84 | 14 | 127 | 521 | 138 | 99 | 1,374 | 263 |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| races | classes | subclasses | spells | feats | backgrounds | magic items | Wild Shape forms |

<!-- /github-only -->

- Tracks spell slots, uses, ki and hit dice, and restores each on the right rest
- Levelling down, changing race or removing a feat removes everything it gave
- Imports a filled-in official 5e PDF character sheet
- The same character file opens on desktop and Android
- A DM screen on desktop: party, initiative, maps in 2D and 3D, a players' window, notes and quests
- No account or internet connection needed

---

## Get started

### Run it from source

You need **Python 3.10 or newer**.

```bash
pip install -r packaging/requirements.txt
python dnd_app/run_dnd_creator.py
```

### Build it yourself

- **Windows** — `packaging\windows\build_exe.bat` makes `dist\MIMIC.exe`: one file, no Python needed
- **macOS / Linux** — `./packaging/windows/build_exe.sh` makes `dist/MIMIC`
- **Android** — `packaging\android\clean_build_android.bat` makes `dist\MIMIC.apk` to copy to your phone
- **A new computer** — double-click `packaging\setup_new_computer.bat` once first: it installs what both builds need (Python; WSL, Java and the Android tools)

The guides — [Windows, macOS & Linux](packaging/windows/README.md) and [Android](packaging/android/README.md) — cover first-time setup. The version, **8.0.0**, is set in one place (`dnd_app/ui_android/buildozer.spec`), and both the APK and the Windows EXE (right-click → Properties → Details) carry it.

### Troubleshooting

- **"No module named 'PySide6'"** — run `pip install -r packaging/requirements.txt`.
- **The app closes after a while with "deallocating None"** — that's PySide6 6.12.0 on Python 3.11 or older. Run `pip install -r packaging/requirements.txt` again (it installs a PySide6 without the fault), or use Python 3.12 or newer.
- **The built program starts and closes straight away** — run it from a terminal to see the error, delete `dist/` and `packaging/windows/build/` and rebuild, and check that `dnd_app/ui_desktop/splash/` and `dnd_app/ui_desktop/icon.ico` exist.
- **The splash screen looks frozen** — update to the current source: the startup work runs in the background so the splash keeps moving.

---

## Using MIMIC

<details open>
<summary><b>Your first character</b></summary>

1. Press **Create New Character** on the start screen (or **File → New Character**). The wizard has six steps, with a bar along the top showing where you are:
   - **Race:** search the races, then pick one to see its bonuses, subraces and traits.
   - **Abilities:** standard array, point buy, roll or enter your own. Your race's +1s go where you tap.
   - **Class & Background:** your name and alignment, a class, and a background.
   - **Spells & Choices:** what level 1 asks you to pick (a subclass for a Cleric, Sorcerer or Warlock, skills, Expertise, languages, tools) and your starting spells. A skill you already have is greyed out; hover over it (press and hold on Android) to see where it's from. A class with no spells calls this step **Choices**.
   - **Equipment:** your class's starting gear as A or B picks, beside what you'll start with.
   - **Summary:** the whole character, with an edit button on each card, and **Create Character**.
2. When it finishes, the sheet opens and the character is saved.
3. Anything the wizard didn't ask (a Variant Human's feat, say) waits on the **Choices** tab, which pulses until you're done.

To bring in a paper character, use **Import PDF Sheet** on the start screen with a filled-in official character sheet (see *Saving, sharing and PDFs*).

</details>

<details open>
<summary><b>Finding your way around</b></summary>

| Desktop tab | Android screen | What's there |
|---|---|---|
| Overview | Overview | Each ability with its saving throw (the modifier rolls the check, the dice the save; tick a save for an extra proficiency), skills (right-click one to set proficiency or expertise), senses with passive Perception, Investigation and Insight, and your languages, armour, weapon and tool proficiencies with **DM-granted proficiencies…** |
| Combat | Combat, Actions | HP and AC, Initiative and Speed, death saves, weapons, conditions and effects, Wild Shape, everything you can do on a turn, and **New Turn** |
| Inventory | Inventory, Infusions | Loadout (what you hold and wear, slot by slot, with attunement and tattoos), Inventory (everything else), an Artificer's Infusions, coins and carrying, and the Equipment and Magic Items browsers |
| Spells | Spells | Slots, Spell Resources (Sorcery Points, Arcane Ward, Bardic Inspiration, Channel Divinity, free casts…), the Spellcasting table, My Spells and the Spell Browser |
| Creatures | Creatures | Every stat block of yours, in groups to open and close: Mounts, Companions, Familiars, Summons, Wild Shape, Vehicles and Other. Beside them, the Bestiary (choose a creature, press Add Selected and pick its group) and Mounts & Vehicles. Right-click a creature (press and hold on Android) to move it, set its max HP or remove it |
| Features | Features | Your race, background, feats and each class by level, the next level faded; a feature opens to all it says and your picks (Metamagic, invocations, maneuvers…), and the feats and gifts your DM grants |
| Notes | Notes | Character (appearance, background, and personality, ideals, bonds and flaws with your background's suggestions to pick or roll), Backstory, and your own pages in groups you make; drag a page onto a group to move it |
| Choices | Choices | **Level Up** and **Level Down**, a row per class with its subclass and ⋯ (change the class, or remove it), your identity, and anything still to pick |

- **The magnifying glass opens the details** of a spell, item or feat, on both apps.
- **Search everything:** Ctrl+K on desktop (on Android, the search box at the top of the menu) finds any spell, action, item, feature, feat, condition, creature or page by name, yours first, and says where it lives. Enter or a tap goes there; the magnifying glass shows its details.
- **Session summary:** on one of your Notes pages, **Session summary** (beside **+ New entry**) lists what happened since you opened the character, the last summary or the last long rest: damage and healing, spells cast, items used up, what you gained (XP, items, gold) and rests, plus your rolls if you want them. Untick what you don't want and it goes under today's heading, as text you can edit.
- **Your picture:** click the round portrait beside your name at the top of the sheet (tap it on Android) to use a picture of your own, then drag and zoom it into the circle. Without one, it's your class's emblem.
- **On desktop, right-click a row** for everything else it can do (Cast, Study, Remove…) and hover anything for its numbers. **On Android, press and hold.**
- **Rest** sits at the top of the desktop sheet (and in the Android menu). It asks short or long, shows what the rest gives back, takes the hit dice to spend, offers what you can change on it (prepared spells, a pact weapon, an Armorer's model…), and lists everything else it lets you do, from Song of Rest to attuning to an item.
- **Help on a rest** is ticked there too: your Song of Rest or Chef's food (tick it, then say what you rolled), Celestial Resilience's temporary hit points, Tireless, and what your party gives you (a bard's song, a chef's food, an ally's Inspiring Leader).
- **The bar at the top is your health bar** (the menu bar on desktop): it fills with your hit points, temp HP after them, and turns amber then red as they drop. On desktop your name is on it too; click it to rename. (Settings can turn the bar off.)
- In a narrow window the tab names shorten; hover one for its full name.

</details>

<details>
<summary><b>Playing a turn</b></summary>

- **New Turn** gives back your action, bonus action and reaction, ends turn-long effects and resets once-a-turn extras. Until then, a card whose action you've spent is greyed out.
- **Rounds left:** a spell of a minute or less counts its own rounds once it's cast (Bless, Hold Person, a smite…), and so do Rage and the other one-minute class features. Give any effect or condition a count with its hourglass. Each New Turn takes a round off and ends what has run out, saying so. Longer spells (10 minutes, an hour) last until you end them.
- **Use** (or **Cast**) on a card spends what it costs — a slot, ki, a use — turns its effect on, and says what it did and what's left. When there's a choice to make, it asks.
- **Attacking:** a weapon's **Hit** button (**Roll to Hit** on Android) rolls the d20 and says what AC it hits. Under the roll is what you can add to it, each with its cost: Precision Attack, Lucky, Guided Strike, Emboldening Bond… Press **Add** and it's paid for and rolled at once, and the total updates. **If it misses** lists what can turn a miss around: Favored by the Gods, Stroke of Luck, Focused Aim… Below that is what you can add to the hit: Sneak Attack, a smite, a maneuver… The **Attack** action card asks which weapon first. On a critical hit, the dice shown are already doubled.
- **Damage is your roll.** Every damage line says what to roll and its type; roll it yourself, or open the Dice Roller (the d20 at the top of the sheet, Ctrl+D).
- **The Dice Roller:** pick dice or type them (2d6 + 1d4 + 3, 4d6kh3), add one of your bonuses, take advantage or disadvantage on a d20, and roll. Its **history** keeps every roll the sheet makes too: checks, saves, initiative, attacks (and whether they hit), hit dice and what your actions roll, saved with the character. Click a roll of your own to roll it again.
- **The Bestiary** (beside your creatures on the Creatures tab, or Ctrl+B for a window of its own; on Android, in the menu): every creature, 2,754 of them, to find by name or type and narrow by type, size, challenge rating and how it moves, with the whole stat block. Where Monsters of the Multiverse reprinted one, both are there, the reprint marked (MPMM). Your own creatures are on the **Creatures** tab (Ctrl+Shift+B).
- **Advantage and disadvantage are reminders.** Every roll is one d20, with a note of what the sheet knows applies (Reckless Attack, Poisoned, exhaustion…). Roll the second die yourself, since cover, the target and your DM can change it. Advantage you spend something on, like Inspiration, is rolled for you.
- **Taking damage:** type the amount and press **Damage**. Halve it yourself for a resistance; yours are listed just below. Temporary hit points, concentration saves, Wild Shape hit points and death saves follow on their own.
- **Undo:** **Undo** on the Hit Points card puts your hit points, temp HP and death saves back as they were before the last Damage or Heal. It's there until your hit points change some other way, and on the YOU DIED screen if that's where the slip left you.
- **Buffs from someone else:** when an ally casts Bless, Guidance, Haste and the like on you, add it with **＋ Add** on the Combat tab's **Effects** page (on Android, **Effects on You** on the Combat screen) so its bonuses count. Its hourglass counts down the rounds it has left, and it comes off when they run out.
- **Conditions** go on with **＋ Add** and show up on the rolls they change. Hover one for what it does; right-click it to take it off or read the rules. Exhaustion's level is the six pips under them. On Android, tap a condition to put it on or take it off, and press and hold it for what it does.
- **Wild Shape:** the Wild Shape card on the Combat tab lists the forms you can take, strongest first. Anything that needs hands asks before going ahead.
- **Initiative** is on the Combat tab, beside Speed: click it to roll. **Inspiration** is at the top of the desktop sheet.
- **Before any roll** (check, save, initiative or attack) it asks if there's something to decide first: cast Guidance or Resistance, give yourself advantage (Inspiration, Tides of Chaos, Kenku Recall) or use a Portent roll.
- **Checks, saves and initiative** roll the same way as an attack. What always applies is already counted (Reliable Talent, Bless on a save, Halfling Lucky, Jack of All Trades…). Then each thing you can still add has an **Add** button and its cost: a superiority die, a Bardic Inspiration, your reaction, a use. Press **Done** when you're finished.
- **Tools:** each tool you're proficient with and carry has a card on the **Other** tab that rolls a check with it. It asks which ability, since that's your DM's call, with the usual one first. A Thief's **Fast Hands** card can do the same with your bonus action.
- **Concentration saves:** when you take damage while concentrating, the sheet asks for the save: roll it there, or type in the number on your own d20 and your bonus is added for you. A failed save ends the spell, unless the sheet knows you have advantage on it (War Caster); then your second d20 decides.
- **Concentration ends on its own** when you can't keep it: incapacitated, paralyzed, petrified, stunned or unconscious (asleep too), raging, or at 0 hit points. The sheet says why it ended.

</details>

<details>
<summary><b>Spells</b></summary>

- **Preparing:** tick the spell in My Spells. Spells your class, race or a feat gives you are always prepared, and can't be removed. Nor can a Cleric's, Druid's, Paladin's or Artificer's own list spells — the class knows them all — but they prepare and unprepare like any other.
- **Where to cast:** cantrips and bonus-action and reaction spells always have a card on the Combat tab. A leveled spell that takes an action only shows there once you pin it with ☆ (on Android, press and hold → Add to favourites), so a long spell list doesn't bury your Action tab. Anything slower is cast from My Spells: right-click → Cast, or Cast as Ritual.
- **The Spellcasting table** lists each class, your race and each feat that gives you spells, with its own ability, save DC and attack. A racial spell uses its own row, not your class's.
- **Which slot:** a spell that does more from a higher slot (Cure Wounds, Aid, Fireball, a smite…) asks which slot to cast it with when you have more than one level free, and says what the higher slot adds. Any other spell uses the lowest slot free.
- **Free casts** from your race or a feat have their own counter, and Cast spends it before a slot. A spell a feat gives at will (Drow High Magic's Detect Magic) never takes one, and Strixhaven Mascot's Find Familiar is cast as a ritual.
- **The Spell Browser** shows the spells your classes can learn now: on their lists, at a level each class learns, and with room left. Once a class has learned all its spells or cantrips, the browser says so and stops offering them; remove one (a misclick, say) and that pick is free again. A spell two of your classes share counts for whichever has room, and a Wizard's spellbook never fills up. An Eldritch Knight's spells are abjuration or evocation (an Arcane Trickster's enchantment or illusion), apart from one from any school at 3rd level and one more at 8th, 14th and 20th. **Ignore restrictions** shows every spell and lifts the limits, if your DM allows it.
- **Spell scrolls** are read from their card on the Combat tab (Actions on Android), like any other action.

</details>

<details>
<summary><b>Gear, magic items and your creatures</b></summary>

- **Adding things:** pick a browser on the right of Inventory (Equipment or Magic Items), then double-click a row, or select it and press **Add Selected to Inventory**. An Artificer's Infusions are beside them.
- **Equip** a weapon to give it a Hit button on the Combat tab. **Wear** armour and it goes into your AC.
- **Every item shows what it weighs and what it's worth**, for the whole stack, from the rules' tables. The same item is one row with how many you have: the trash takes one, and setting the number lower does too (on Android, press and hold → How many). A weapon, armour or shield you no longer have isn't in hand or worn any more. Your background's artisan's tools, instrument or gaming set is the one you picked for it, so its check has a card too.
- **Using an item** is its card on the Combat tab (Actions on Android), the same as every other action: a potion, a scroll, a tinderbox, a flask to throw, a check with a tool you carry. Drinking a potion takes your action (a bonus action under the 2024 rules). The inventory only lists them, with what each one does.
- **Magic items** only work while they're ticked **Eq'd**, and **Attuned** if they need it. The list's title shows how many you can attune.
- Some items ask a question when you add them: which of your own weapons a +1 goes on, which spell a scroll holds, what damage type a Ring of Resistance guards against.
- **Manuals and tomes:** right-click → Study.
- **Ammunition** comes out of your inventory a shot at a time. Set a magic stack's count from its right-click menu.
- **A mount or a vehicle**: the Mounts & Vehicles tab beside the Bestiary on the Creatures page adds it, with its stat block, in Mounts or Vehicles.

</details>

<details>
<summary><b>Levelling up, and changing your mind</b></summary>

- **Level Up** is on the Choices tab: pick the class to level or add (it shows what the level adds: hit points, spell slots, spells to learn), then make that level's choices. A new class needs the multiclassing scores, for your current classes and the new one (Monk: Dexterity 13 and Wisdom 13; Fighter: Strength 13 or Dexterity 13). One you can't take yet is greyed, with what it needs.
- **Swapping a spell:** a Bard, Sorcerer, Warlock, Ranger, Eldritch Knight or Arcane Trickster gaining a level can replace one of its spells with another it can learn at the new level, right in the level-up (on Android, on the Choices tab once the level is gained). A **Wizard** adds two spells to its spellbook there, free, or later from the Spell Browser.
- **Spells to learn:** while a class has cantrips or spells left to learn (a Wizard's free spellbook spells too), a card on the Choices tab says how many, with a button to the Spell Browser. It counts as a pending choice until they're learned.
- **Level Down** takes a level away, and a class's **⋯ → Remove** the whole class, with everything it brought: invocations, maneuvers, the spells it alone gave. Level back up and you're asked again. **⋯ → Change class** swaps it for another at the same level; the new class's subclass and choices wait on Choices.
- Change your race, subrace, background, alignment or a feat later and the same clean-up happens. Anything new to pick waits on Choices (a new alignment asks for Divinely Favored's spell again).
- Your own edits to skills and saves on the Overview stay until you press their **↺ Reset**.
- **XP levelling:** Settings → Advancement → Leveling → Experience Points adds an XP tracker and says when you can level. You still level up yourself.

</details>

<details>
<summary><b>For DMs and house rules</b></summary>

- **DM-granted proficiencies…** (Overview): any weapon, armour, tool or language, picked from the list or typed in.
- **The Features tab** grants a feat outside a level-up, with all its rules (its +1 and any spells to pick wait on Choices; Remove takes it all back), or a DM reward: a Character Secret, Supernatural Gift, Dark Gift or replacement background feature.
- **Ignore restrictions** in the Spell Browser: learn any spell, at any level, with no limits.
- **A custom race**, in the race list.
- **Table rules**, in Settings and saved with each character: feat prerequisites, multiclass ability requirements, the DMG and Xanathar's optional actions (Disarm, Overrun, Tumble…), maximum hit points every level, component restrictions, and Tasha's optional class features (Eldritch, Martial, Cantrip, Bardic and Sorcerous Versatility, and Harness Divine Power).

</details>

<details open>
<summary><b>Running a game: the DM screen</b> (desktop)</summary>

**Run a game** on the start screen opens the DM screen of the campaign you ran last (or asks which); **DM screen** before a campaign folder's name opens that one. The party is the characters in the folder: players send theirs as exported `.json` files, and **Import → Character…** (Ctrl+I) puts them there. A newer file of one already there (a level-up) replaces it, keeping its damage and conditions. What you track is kept in the DM screen's own file, one per campaign in `Documents/MIMIC/Maps`, never in the players' characters.

The pages: **Map** first, then Party, Notes and Tools; the books along the right.

| Tab | What's there |
|---|---|
| Party | Players, Enemies and Allies as tabs. A player's card has hit points, AC, spell save DC, passive Perception, Insight and Investigation, conditions and timers. A monster's card is sized by its chess piece (a king's whole stat block, a pawn's line), monsters of one kind share a card, and **Open** shows any stat block in full. Beside it: the initiative and the encounter's difficulty |
| Map | Your maps in categories, and the map editor (below) |
| Notes | Notes in sections: Sessions, NPCs, Enemies, Places, Quests, Loot, House rules, Loose ends, and your own. A note links to a player, a monster, a map, another note or anything in the books. Quests show as a board: Open, Active, Done and Failed |
| Tools | Roll up loot, an encounter, names, a shop, a tavern, the weather or an adventure hook; work out travel, falling and jumping, carrying, coins, dice and encounter difficulty |
| Spells, Monsters, Items, Feats, Rules, Traps, Tables, Lore | A browser for each. A spell's area goes onto the map, a monster into the fight, and a table rolls |

- **In a fight:** add monsters with **Add monster** (Ctrl+M), roll their initiative, type the players', and step through the turns (Ctrl+Right, Ctrl+Left). Click a row for its card, double-click for its stat block.
- **Recharge:** a "Recharge 5–6" action has a chip on the monster's card. Press it when it's used; at the start of the monster's next turn the d6 is rolled and the initiative says whether it's back.
- **Timers** (**+ Timer** on a card): a spell or effect, in rounds, on a creature, held by its caster when it needs concentration. It counts down on the holder's turn and ends itself.
- **Search** (Ctrl+K): who's in the fight, your notes and maps, then every book.

**The map editor** is laid out like Word: a quick row along the top, then tabs of big and small buttons that fold up as the window narrows. Each tool has a key (**Keys and help** on the Map tab lists them).

- **Build:** rooms (B), walls (W) and doors (O), stairs and slopes (S), and floors for storeys and cellars (Page Up, Page Down). **Import → Map (2D)…** puts a battle map picture underneath to line up and trace (T); the trace snaps gently to the walls you've drawn. The grid grows to fit.
- **Dress:** ground looks and hazards (F), shapes (K), trees and scenery (G), and lights or darkness (L) whose rings stop at walls, each with an on/off switch.
- **Play:** drag the party (checkers) and monsters (chess pieces) on from the turn order. Ctrl+click or drag a box to select several; Ctrl+C, Ctrl+V, Ctrl+D. Select a piece for its hit points, conditions and size; pieces go up and down stairs.
- **Spell areas** (A): click where it starts and drag to aim, in 5-degree steps. **Saves and damage** lists every creature caught: roll its save or type the player's, against your DC, and deal the damage, halved on a save, with resistances and immunities counted.
- **Moving:** pick a creature, point at a square to see its way there (round walls, closed doors, scenery and foes) and how far that is, and click: it slides there. Its card counts the feet moved this turn beside its speed (nothing stops a Dash). Dragging moves a piece freely.
- **Click a creature** for a card beside it: hit points, bloodied or down, conditions, concentration, timers, what it's spent. On stairs, the card has a button up or down them (or Page Up / Page Down).
- **Wall of Fire** drags from point to point, up to 60 ft, a foot thick and one square deep. It follows the grid lines (unless you turn **Follow the grid** off) and stops at the first wall in its way (unless **Through walls** is on). Its hot side's 10 ft is shaded, and a creature ending its turn there or inside it gets a 5d8 fire reminder in the initiative. It can be a ring up to 20 ft across instead, hot inside or out.
- **Hints:** marks (M) paint squares for you or the players too; twinkles (N) put a glint on the players' map.
- **View:** Day, Dusk or Night; the map through one creature's eyes; 2D or 3D (Ctrl+3), the 3D lit by every light with walls casting shadows.
- **The players' window** goes on a screen they can see, with fog of war and what the party can see from where they stand. It changes only when you press **Show players** (Ctrl+Enter). It can show the turn order with each one's portrait or piece (names, or names and who's bloodied). Alt+click pings a spot on both maps.

</details>

<details>
<summary><b>Saving, sharing and PDFs</b></summary>

- **Everything is saved in `Documents/MIMIC`:** characters in its `Characters` folder, one `.json` file each, with each character's exported sheets in a folder of its own; the DM screen's maps, notes and fights in its `Maps` folder. Settings → Character Folder changes where characters go; on Android it has to be inside Documents or Download. (Before 8.0 it was `Documents/MIMIC Characters`: whenever MIMIC finds that folder it moves what's in it across and removes it; a file in both places keeps the newer, the other going in `Older copies`.)
- **It saves itself** when you create a character, level up or down, or confirm a choice. For anything else, save with **Ctrl+S** (Android: Save & Export → Save). Leaving a character with unsaved changes asks first, whichever way you leave: back to the menu, another character opened, a new one started, the window closed.
- **A backup of what's unsaved:** while you have unsaved changes, a copy is kept next to the character's file (`<name>.autosave.json`): written every minute, and on Android whenever you leave the app. If the app ever closes before you've saved, opening that character offers the changes back. Saving, or choosing to discard, removes the copy.
- **If something goes wrong**, it's noted in `mimic_error_log.txt`: next to MIMIC.exe on desktop, in the character folder on Android. Send that file along with what you were doing.
- **The start screen** lists your characters, the last played first. **Continue** opens that one; a search box (by name, class, race or folder) appears once there are more than five. Double-click a row to open it, or tap its card on Android.
- **Campaign folders:** on the start screen, the folder button on a character moves it into a folder.
- **Between your phone and your computer**, copy the `.json` file across. Open it with **File → Open…** (Ctrl+O), or **Save & Export → Import…** on Android.
- **File → Duplicate Character** (Ctrl+Shift+D) makes a copy to try a different build on.
- **Export** (Ctrl+E): the official character sheet, filled in, as a PDF, or a plain-text summary for your DM. Android can export the character file too.
- **Spell cards** (Export → Spell cards; on Android, Save & Export → Spell cards): a PDF of cards to print and cut out, one for each spell: the spells you can cast now, every spell you know, or your ★ favourites, nine playing cards or four index cards to a page. Each card has the spell's casting time, range, components and duration, what it does, what a higher slot adds, and (if you like) your own save DC, attack and damage, with a bar in your class's colour. **Save ink** prints them white with black lines.
- **Importing a PDF sheet** (the start screen, or File → Import from PDF Sheet…):
  - only the official 5e sheet works; D&D Beyond's PDF and homemade sheets can't be read
  - it has to be typed in: a scan, photo or handwritten sheet has no text to read
  - a "printed to PDF" (flattened) sheet loses its tick boxes, so proficiencies are worked out from the bonuses; check prepared spells and death saves
  - the sheet only has room for so many spells per level, so any that didn't fit aren't there to bring in
  - anything it can't match is kept, word for word, on an *Imported from PDF* notes page, with a list of things to check

</details>

<details>
<summary><b>Settings</b></summary>

Open them with **Ctrl+,** on desktop, or from the menu on Android.

- **Appearance:** 32 themes (16 dark, 16 light, each dark theme paired with a light one), all meeting WCAG AA contrast, and the text size (Small, Medium or Large).
- **Health bar:** the menu bar (desktop) or the top bar (Android) fills with the open character's hit points. On unless you turn it off.
- **Immersion:** Immersive Health drains some of the colour from the sheet as you lose hit points; Immersive Exhaustion closes a dark frame in from the screen's edges with each level of exhaustion. Each is Full, Reduced or Off. The numbers never change, and Reduced never covers any text.
- **Character Folder:** where characters are saved.
- **Saved with each character:** levelling by milestone or XP, the table rules (see *For DMs and house rules*), and **DM Secrets**: cosmetic extras, off by default.

</details>

<details>
<summary><b>Keyboard shortcuts</b> (desktop; ⌘ in place of Ctrl on a Mac; also under Reference → Shortcuts)</summary>

| Keys | Does |
|---|---|
| Ctrl+N | New character |
| Ctrl+O | Open a character file |
| Ctrl+S | Save |
| Ctrl+E | Export |
| Ctrl+Shift+D | Duplicate the character |
| Ctrl+D | Dice Roller (the d20 at the top of the sheet) |
| Ctrl+B | Bestiary, in a window of its own |
| Ctrl+Shift+B | Your creatures (the Creatures tab) |
| Ctrl+R | Rest, short rest picked |
| Ctrl+Shift+R | Rest, long rest picked |
| Ctrl+1 … Ctrl+9 | Jump to that tab (each tab's tooltip says its keys) |
| Ctrl+K | Search everywhere: any spell, action, item, feature, creature or page |
| Ctrl+F | The search box of the tab you're on, or the start screen's |
| Ctrl+, | Settings |
| Ctrl+Q | Quit |
| **DM screen** | |
| Ctrl+K | Search the fight, your notes and maps, and every book |
| Ctrl+Right / Ctrl+Left | Next turn / back a turn |
| Ctrl+M | Add monsters from the Bestiary |
| Ctrl+I | Import a player's character |
| V B F W T G K A L H M N E | Map tools: Select, Room, Ground, Wall, Trace, Environment, Shape, Spell area, Light, Fog, Mark, Twinkle, Erase |
| O / S | Doors with the Wall tool / stairs with the Room tool |
| Ctrl+C / V / X / D | Copy, paste, cut, duplicate on the map (Ctrl+Z / Ctrl+Y undo, redo) |
| Right-drag / middle-drag | Move the map's view / turn it (in 3D, tilt it too) |
| Ctrl+3 | 2D or 3D |
| Ctrl+Enter | Show the players what your map shows |
| Alt+click | Ping a spot on both maps |

</details>

<details>
<summary><b>On Android</b></summary>

- **The menu** has every page of the sheet, plus Rest, the Dice Roller, the Bestiary, Settings, Reference (what the book codes stand for), Save & Export and Credits.
- **Buttons** for common actions (Cast, Equip, Drink, Use), a magnifying glass for details, and press and hold for the rest: preparing, favourites, attunement, removing.
- **Favourite a spell** (press and hold → Add to favourites) to cast it from the Combat screen.
- **Holding − or +** on a quantity or an ammunition count changes it by 5.

</details>

---

## What's in it

- **84 races** with their subraces, and a custom race. Where Monsters of the Multiverse reprinted a race, both versions are there
- **14 classes**, Blood Hunter included, with **127 subclasses**
- **521 spells** across all nine levels
- **138 feats** and **99 backgrounds**, from the 2014 rules
- **1,374 magic items**, each wired to your sheet: AC, saves, skills, resistances, a weapon's bonus and extra damage, its spells, charges and uses. What's left to you and your DM shows as a reminder
- **Every standard weapon and armour**, plus silvered and adamantine weapons
- **263 Wild Shape forms**: every beast in the Bestiary, and the four elementals for a Circle of the Moon druid, each with its full stat block and a sound of its own for the immersive spell names
- **2,754 creatures** in the Bestiary, each with its full stat block
- **Companion stat blocks** for the Steel Defender, Wildfire Spirit, Drake Companion, Dancing Item, the Primal Companions, the Eldritch Cannon and mounts
- **Summons from the Bestiary**: Conjure Animals and the other Conjure spells, Animate Dead, Create Undead, Danse Macabre, Find Familiar, Find Steed and Find Greater Steed, Giant Insect, the demon and devil spells and Summon Beast, Summon Fey and the other spirit spells, and the Figurines of Wondrous Power, Bag of Tricks, Horn of Valhalla and the elemental bowls and braziers. Each creature is on your Creatures page with its own hit points, and one held by concentration goes when it ends
- **Polymorph, True Polymorph and Shapechange** into any creature they allow, your sheet becoming it
- **A DM screen** (desktop): party cards, initiative with recharge and timers, encounter difficulty, a map builder in 2D and 3D with a window for the players, notes with a quest board, a Tools tab, and browsers for spells, monsters, items, feats, rules, 85 traps and hazards, 1,932 tables and 546 deities, cults and boons
- **Shared rules code:** desktop and Android build, level and save a character the same way

<!-- github-only -->
## Screenshots

<p align="center">
  <img src="docs/images/desktop-overview.png" width="49%" alt="Desktop: the Overview, with abilities and saves, skills, senses and proficiencies">
  <img src="docs/images/desktop-spells.png" width="49%" alt="Desktop: spellcasting, spell slots and metamagic">
</p>
<p align="center">
  <img src="docs/images/desktop-gear.png" width="49%" alt="Desktop: the Loadout, what is in each hand and worn slot and what is attuned, beside the magic item browser">
  <img src="docs/images/android-spells.png" width="24%" alt="Android: spells">
  <img src="docs/images/android-equipment.png" width="24%" alt="Android: the Loadout">
</p>
<p align="center">
  <img src="docs/images/desktop-creatures.png" width="49%" alt="Desktop: the Creatures tab, your creatures in groups beside the Bestiary">
  <img src="docs/images/android-menu.png" width="24%" alt="Android: the menu, with the Bestiary and Reference">
  <img src="docs/images/android-overview.png" width="24%" alt="Android: the Overview">
</p>
<p align="center">
  <img src="docs/images/desktop-features.png" width="49%" alt="Desktop: the Features tab, each class down its levels, Metamagic open to the picks">
  <img src="docs/images/android-features.png" width="24%" alt="Android: Features">
</p>
<p align="center"><sub>Mat Cauthon, a level 5 Half-Elf Sorcerer (Wild Magic), on desktop and Android.</sub></p>
<p align="center">
  <img src="docs/images/desktop-wizard-choices.png" width="49%" alt="Desktop: making a character, the Spells & Choices step with the Sorcerous Origin, Dragon Ancestor and skills beside the starting spells">
  <img src="docs/images/android-wizard-choices.png" width="24%" alt="Android: the Spells & Choices step">
  <img src="docs/images/android-wizard-summary.png" width="24%" alt="Android: the Summary before Create Character">
</p>
<p align="center">
  <img src="docs/images/desktop-wizard-summary.png" width="49%" alt="Desktop: the Summary step, the whole character with an edit button on each card">
</p>
<p align="center"><sub>Making a new character: a level 1 Half-Elf Sorcerer (Draconic Bloodline).</sub></p>
<p align="center">
  <img src="docs/images/desktop-dm-party.png" width="49%" alt="The DM screen's Party tab: the enemies' cards by chess piece, a young red dragon's whole stat block with its Fire Breath spent, beside the initiative and the encounter's difficulty">
  <img src="docs/images/desktop-dm-map.png" width="49%" alt="The map editor: the ribbon's Play tab over a map of rooms and a corridor, the party as checkers and the monsters as chess pieces, a wall of fire across the goblins' room">
</p>
<p align="center">
  <img src="docs/images/desktop-dm-3d.png" width="49%" alt="The same map in 3D: walls, stairs, water, the monsters as red chess pieces and the wall of fire as a tall red sheet">
  <img src="docs/images/desktop-dm-players.png" width="49%" alt="The players' window: the map as the party sees it, with the turn order down the side, each one's portrait or piece and who is bloodied">
</p>
<p align="center">
  <img src="docs/images/desktop-dm-saves.png" width="49%" alt="A fireball's saves: each creature caught, its Dexterity save typed in or rolled against DC 13, and the damage it takes">
  <img src="docs/images/desktop-dm-quests.png" width="49%" alt="Notes: the quest board, with Open, Active, Done and Failed columns">
</p>
<p align="center">
  <img src="docs/images/desktop-dm-search.png" width="49%" alt="Ctrl+K search on the DM screen: fire found in the monsters, spells and items">
  <img src="docs/images/desktop-dm-tools.png" width="49%" alt="The Tools tab: a hoard rolled on the treasure tables, coins, gems and magic items">
</p>
<p align="center"><sub>The DM screen (desktop): The Sunken Bell, a party of four against goblins, ogres and a young red dragon.</sub></p>
<!-- /github-only -->

---

## Sources covered

| Category | Sources |
|----------|---------|
| **Core rules** | PHB and DMG (2014) |
| **Supplements** | XGE, TCE, VGM, MTF, MPMM, SCAG, EEPC, FTD, BGG, SatO, BMT, AAG, SAiS |
| **Settings** | ERLW, GGR, EGW, MOT, VRGtR, SCC, DSotDQ, AI |
| **Adventures** | Curse of Strahd, Ghosts of Saltmarsh, Tomb of Annihilation, Baldur's Gate: Descent into Avernus, Icewind Dale: Rime of the Frostmaiden, The Wild Beyond the Witchlight |
| **Smaller releases** | One Grung Above (grung), Locathah Rising (locathah), The Tortle Package (tortle) |
| **Plane Shift** (unofficial) | Amonkhet, Ixalan, Zendikar and Kaladesh races, two Kaladesh backgrounds, and the Amonkhet domains (Ambition, Solidarity, Strength, Zeal) |
| **Others** | A few feats from other publishers: the Tenders' Flamewoken, Forest Sage and Plantmender, and crafting and harvesting feats such as Adroit Crafter and Expert Harvester |

---

<!-- github-only -->
## Project layout

```
dnd_app/
  core/              The rules engine both apps share
    character.py       the character itself, and rests
    builder.py         what race, class, background and feats grant
    calculator.py      AC, saves, skills, HP, slots, speed... (update_all)
    choices.py         what's left to pick, and the clean-up after a change
    actions.py         every action, bonus action and reaction a character has
    action_use.py      what pressing Use on one does
    attacks.py         every attack, its roll and what a hit can add
    checks.py          every d20: checks, saves, initiative, an attack's roll, and what adds to them
    riders.py          the extra damage on a weapon hit, by damage type
    spellcasting.py    spell limits, components, free casts, scrolls
    spell_effects.py   what casting a spell does to your own sheet
    effects.py         buffs, conditions and other active effects
    magic_items.py     item effects, attunement, owned copies
    item_details.py    what an item's details page says, on both apps
    inventory.py       weights and values, stacks, starting gear, taking items out
    dying.py, ammo.py  damage and death saves; ammunition
    save_load.py       save files, the save folder, old-save upgrades
    pdf_sheet.py       the official 5e PDF sheet, both ways
    readme.py          this file, as both apps' Credits screens show it
    dm_*.py            the DM screen's records: party and initiative, combat, maps, vision, notes, browsers, tools
    error_log.py       mimic_error_log.txt: what went wrong, for fixing it
  data/              Game data: races, classes, spells, feats, items, stat blocks...
    phb2024/           the 2024 rules' data, for later
    themes.py, icon_data.py, flavor_text.py   shared by both apps' looks
  ui_desktop/        The desktop app (Qt Widgets): pages/, dialogs/, style/, and dm_*.py, the DM screen
  ui_android/        The Android app (Qt Quick/QML): bridge/, qml/
  run_dnd_creator.py The desktop app's launcher (from source, and the Windows build's)
  main.py            The Android app's launcher (the build puts it in the APK)
docs/                The reference lists the game data is checked against
tests/               Tests for the rules code: `python -m pytest tests`
packaging/
  setup_new_computer.bat   one click: what both builds need on a new computer
  requirements.txt   what the desktop app needs from pip
  windows/           build_exe.bat / .sh and MIMIC.spec
  android/           the clean build, its first-time setup, the PySide6 wheels and their p4a recipes, p4a_hook.py, icons
dist/                (made by the builds) MIMIC.exe and MIMIC.apk
```

---
<!-- /github-only -->

## Roadmap

- **Clickable cross-references** — a spell, feat or feature named in a description opens its details
- **The 2024 rules** — further off

---

## License

MIMIC is free to use. It is not affiliated with or endorsed by Wizards of the Coast.

D&D 5e content is used under the Open Gaming License (OGL) and/or with permission from Wizards of the Coast.

---

## Credits

**Created by Ethan O'Brien**

**Built with:**
- Python
- PySide6 (Qt), for both the desktop and Android interfaces
- PyInstaller, for packaging the desktop app into a single executable
- Buildozer and python-for-android, for packaging the Android app

**Class emblems** (the pictures for characters without one of their own): icons made by Lorc and Delapouite, from [game-icons.net](https://game-icons.net), under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

**Chess pieces** (the monsters on the DM screen's 3D map): "Low Poly Chess Set" by hanoldaa, from [Sketchfab](https://sketchfab.com/3d-models/low-poly-chess-set-0f440e2b01ca42f8b3fdee8178c51f20), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

**Scenery** (the trees, rocks, cliffs, camp things, fences and docks on the DM screen's map): low-poly models by [SimplePolygon](https://sketchfab.com/SimplePolygon), from Sketchfab, used as made:
- "[FREE] Simple Lowpoly Trees 3D Models", [Sketchfab](https://sketchfab.com/3d-models/free-simple-lowpoly-trees-3d-models-852b73cc6827491681ac56431e790746), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
- "[FREE] Lowpoly Pine Trees 3D Models", [Sketchfab](https://sketchfab.com/3d-models/free-lowpoly-pine-trees-3d-models-bdbe5054e3614e878a93423c8c1ea67a), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
- "[FREE] Lowpoly Volcanic Rocks [Asset Pack]", [Sketchfab](https://sketchfab.com/3d-models/free-lowpoly-volcanic-rocks-asset-pack-4fe6a72f8afa4bafbd03cf384add10f0), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- "[Free] Basalt Rocks", [Sketchfab](https://sketchfab.com/3d-models/free-basalt-rocks-0be6a04359244394bf20961294c74bc7), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- "[Free] Layered Cliffs", [Sketchfab](https://sketchfab.com/3d-models/free-layered-cliffs-eda6c468f54b421ca300db6fd717c66c), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- "[Free] Modular Cliffs V2", [Sketchfab](https://sketchfab.com/3d-models/free-modular-cliffs-v2-77ca829f11c7487989590fb8751521fc), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- "[FREE] Lowpoly Campfires 3D Models", [Sketchfab](https://sketchfab.com/3d-models/free-lowpoly-campfires-3d-models-c8f23780ad914b95ba6f98a221e415fc), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
- "[FREE] Cartoon Wooden Barrels", [Sketchfab](https://sketchfab.com/3d-models/free-cartoon-wooden-barrels-08ffde1bc8ec41ab82d86831cd3b4a39), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
- "[FREE] Lowpoly Minerals 3D Models", [Sketchfab](https://sketchfab.com/3d-models/free-lowpoly-minerals-3d-models-d8e89e5f151342a4a41a6d9b28d61109), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
- "[FREE] Lowpoly Elemental Rune Stones", [Sketchfab](https://sketchfab.com/3d-models/free-lowpoly-elemental-rune-stones-29d0100e6dd14042ad87dc333588db0a), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
- "[Free] Cozy Fences", [Sketchfab](https://sketchfab.com/3d-models/free-cozy-fences-cfafba1e761d44448b3d37d04a30b018), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- "[FREE] Wooden Docks V1 [Asset pack]", [Sketchfab](https://sketchfab.com/3d-models/free-wooden-docks-v1-asset-pack-e373148bc700410b98f864fe7f51393b), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
- "[FREE] Stylized Modular Graveyard Fences V1", [Sketchfab](https://sketchfab.com/3d-models/free-stylized-modular-graveyard-fences-v1-a506f91d086b4c66a1220c8aac7516b5), under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/)
