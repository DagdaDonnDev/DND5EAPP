import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import Mimic

ApplicationWindow {
    id: window
    width: 412
    height: 915
    visible: true
    title: "MIMIC"
    Material.theme: Material.Dark
    Material.accent: Theme.gold
    Material.background: Theme.bg
    Material.foreground: Theme.text
    color: Theme.bg

    // Per-wizard-step Python bridges. These are plain QML properties,
    // set from main.py via win.setProperty(...) AFTER engine.load()
    // completes -- NOT QQmlContext.setContextProperty() before load.
    // With two-or-more setContextProperty() calls before load, screens
    // instantiated by StackView's initialItem/replace() saw their
    // context property permanently resolve to null (confirmed via
    // isolated reproduction: with only one context property registered
    // it eventually resolved; with two, it never did, no matter how
    // long a Timer delayed the retry). A plain property assigned after
    // load doesn't have that failure mode -- QML's normal property
    // binding/notify system correctly retries dependents once it's
    // set. Screens reference these via Window.window.wizardBridge /
    // Window.window.sheetBridge rather than a bare identifier.
    // wizardBridge: the new-character wizard's (bridge/wizard.py), all
    // six steps.
    property QtObject wizardBridge: null
    property QtObject saveLoadBridge: null
    property QtObject sheetBridge: null
    property QtObject diceRollerBridge: null
    property QtObject bestiaryBridge: null
    property QtObject creditsBridge: null
    property QtObject easterEggBridge: null
    property QtObject appSettingsBridge: null

    // Easter egg (matches ui_desktop's main_window.py exactly): naming a
    // character after this app's creator turns the header bar gold,
    // regardless of the active theme.
    readonly property bool creatorNamed: !!(sheetBridge && sheetBridge.name
        && sheetBridge.name.trim().toLowerCase() === "ethan o'brien")

    // Scratch state for content shown inside an MFullPageDialog: that
    // wrapper's default-property mechanism reparents injected content
    // into an Item living inside MFullPageDialog.qml's OWN component,
    // which breaks bare (non-id) property lookups back out to an
    // ancestor id declared at the call site -- reached via
    // Window.window instead, the same way every screen already reaches
    // its own bridge, rather than a bare reference to an outer id's
    // property.
    property var pendingSpellDetail: ({})
    property var pendingItemDetail: ({})
    property var pendingDmRewardDetail: ({})
    property var pendingFeatDetail: ({})

    // Whether a character is actually being viewed right now -- NOT
    // the same as `sheetMode` above, which reads sheetBridge.hasCharacter
    // off the shared character dict and stays true even after
    // goToStartMenu() navigates away from a finished character (the
    // dict itself isn't reset just by navigating, only by
    // startNewCharacter()/loadCharacterIntoSheet() overwriting it).
    // Settings' theme picker needs the real "am I looking at a
    // character's own sheet right now" signal -- see its onPicked.
    property bool characterActive: false

    // Set by the drawer's expandable sub-menu (see NavDrawer.qml's
    // sectionSelected) just before navigating -- consumed once the
    // StackView settles on the new page (see the Connections below),
    // which then scrolls that page to the named section if it exposes
    // a scrollToSection() function.
    property string pendingScrollSection: ""

    // StackView.push()/replace()/initialItem all need an actual
    // Component or Item, not a "Foo.qml" URL string -- passing a URL
    // compiles without error but the pushed page silently never
    // renders any content bound to a context property (confirmed by
    // testing both paths side by side; a Component reference or a
    // direct type instantiation both work correctly).
    //
    // Screens are named by file here and only compiled the first time
    // they're opened (screenComp() below), not all ~11k lines of them
    // before the Start Menu can appear -- the single biggest part of
    // startup. screenComp() still hands StackView a real Component (made
    // with Qt.createComponent and cached), never a bare URL string, for
    // the reason above. Once the Start Menu is up, preloadScreens()
    // compiles the rest in the background so first visits stay quick.
    readonly property string startMenuComp: "StartMenuScreen.qml"
    readonly property string raceListComp: "RaceListScreen.qml"
    readonly property string abilitiesComp: "AbilitiesScreen.qml"
    readonly property string classComp: "ClassScreen.qml"
    readonly property string equipmentComp: "EquipmentScreen.qml"
    readonly property string choicesComp: "ChoicesScreen.qml"
    readonly property string summaryComp: "SummaryScreen.qml"
    readonly property string sheetComp: "SheetCombatScreen.qml"
    readonly property string sheetActionsComp: "SheetActionsScreen.qml"
    readonly property string sheetOverviewComp: "SheetOverviewScreen.qml"
    readonly property string sheetSpellsComp: "SheetSpellsScreen.qml"
    readonly property string sheetEquipmentComp: "SheetEquipmentScreen.qml"
    readonly property string sheetCompanionsComp: "SheetCompanionsScreen.qml"
    readonly property string sheetFeaturesComp: "SheetFeaturesScreen.qml"
    readonly property string sheetInfusionsComp: "SheetInfusionsScreen.qml"
    readonly property string sheetChoicesComp: "SheetChoicesScreen.qml"
    readonly property string sheetNotesComp: "SheetNotesScreen.qml"

    property var _screenCache: ({})
    function screenComp(file) {
        if (typeof file !== "string")
            return file
        var c = _screenCache[file]
        // a background preload still in progress is replaced by a
        // synchronous load (which just finishes the same compile)
        if (!c || c.status !== Component.Ready) {
            c = Qt.createComponent(Qt.resolvedUrl(file))
            if (c.status === Component.Error)
                console.warn("[MIMIC] " + file + ": " + c.errorString())
            _screenCache[file] = c
        }
        return c
    }
    function preloadScreens() {
        var files = [sheetComp, raceListComp, abilitiesComp, classComp, equipmentComp, choicesComp, summaryComp,
                     sheetActionsComp, sheetSpellsComp, sheetEquipmentComp, sheetOverviewComp,
                     sheetFeaturesComp, sheetChoicesComp, sheetNotesComp,
                     sheetCompanionsComp, sheetInfusionsComp]
        for (var i = 0; i < files.length; ++i) {
            if (!_screenCache[files[i]])
                _screenCache[files[i]] = Qt.createComponent(Qt.resolvedUrl(files[i]), Component.Asynchronous)
        }
    }
    Timer { interval: 400; running: true; onTriggered: window.preloadScreens() }

    // The drawer shows a different step list depending on whether the
    // current character is still being built or already finished --
    // "wizard mode" (Race/Abilities/Class/Equipment) vs. "sheet mode"
    // (Combat/Abilities/Proficiencies/Spells/Equipment/Infusions[
    // Artificer only]/Choices/Notes). Driven by
    // CharacterSheetBridge.hasCharacter, which reads a real
    // char["character_created"] field set by the last wizard step
    // (EquipmentWizardBridge.confirmEquipment()) -- not local UI
    // state, so it's correct immediately after a Start Menu "Load" too.
    readonly property bool sheetMode: sheetBridge !== null && sheetBridge.hasCharacter

    // True while the character has level-up choices still to make.
    // Drives the pulsing dot on the header's menu button, the drawer's
    // Choices row and SheetChoicesScreen's Choices tab, so the player is
    // led from wherever they are to the choices waiting for them.
    // Computed once here rather than in each of those bindings.
    readonly property bool choicesPending: sheetMode && sheetBridge.hasPendingChoices
    // a class has spells left to learn: the menu's Spells entry pulses too
    readonly property bool spellsPending: sheetMode && sheetBridge.spellsToLearn.length > 0

    // Each step is greyed out in the drawer until the previous one is
    // actually confirmed -- the player can still get there via each
    // screen's own bottom "Next" button (see advanceToAbilities() etc.
    // below), which is what advances *Bridge.*ConfirmedOnce in the
    // first place; the drawer is a shortcut back to an already-done
    // step, not a way to skip ahead of one that isn't.
    readonly property int wizardReached: wizardBridge !== null ? wizardBridge.reached : 0
    readonly property var wizardNavItems: [
        { label: "Race", icon: "identity", screen: raceListComp, enabled: true },
        { label: "Abilities", icon: "abilities", screen: abilitiesComp, enabled: wizardReached >= 1 },
        { label: "Class & Background", icon: "features", screen: classComp, enabled: wizardReached >= 2 },
        { label: wizardBridge !== null ? wizardBridge.spellsStepName : "Spells & Choices", icon: "spells",
          screen: choicesComp, enabled: wizardReached >= 3 },
        { label: "Equipment", icon: "gear", screen: equipmentComp, enabled: wizardReached >= 4 },
        { label: "Summary", icon: "notes", screen: summaryComp, enabled: wizardReached >= 5 },
    ]
    // The sheet's pages, in the desktop tabs' order: Overview, Combat
    // (and its Actions), Inventory (an Artificer's Infusions after it),
    // Spells, Creatures, Features, Notes -- and Choices last, the setting
    // up and levelling up kept out of the way during play.
    readonly property var sheetNavItemsBase: [
        { label: "Overview", icon: "abilities", screen: sheetOverviewComp, enabled: true,
          sections: ["Skills", "Senses", "Proficiencies"] },
        { label: "Combat", icon: "combat", screen: sheetComp, enabled: true },
        { label: "Actions", icon: "bolt", screen: sheetActionsComp, enabled: true,
          sections: ["Resources", "Action", "Bonus Action", "Reaction", "Passive / Other"] },
        { label: "Inventory", icon: "gear", screen: sheetEquipmentComp, enabled: true,
          sections: ["Loadout", "Inventory", "Add Equipment", "Add a Magic Item"] },
    ]
    readonly property var sheetNavItems:
        (sheetBridge !== null && sheetBridge.isArtificer
            ? sheetNavItemsBase.concat([{ label: "Infusions", icon: "infusions", screen: sheetInfusionsComp, enabled: true }])
            : sheetNavItemsBase
        ).concat([
            { label: "Spells", icon: "spells", screen: sheetSpellsComp, enabled: true,
              sections: ["Spell Slots", "Known Spells", "Add a Spell"],
              pulse: window.spellsPending },
            { label: "Creatures", icon: "paw", screen: "SheetCompanionsScreen.qml", enabled: true },
            { label: "Features", icon: "features", screen: sheetFeaturesComp, enabled: true },
            { label: "Notes", icon: "notes", screen: sheetNotesComp, enabled: true,
              sections: ["Character", "Backstory"].concat(
                  sheetBridge !== null ? sheetBridge.notesPages.map(p => p.title) : []) },
            { label: "Choices", icon: "choices", screen: sheetChoicesComp, enabled: true,
              pulse: window.choicesPending },
        ])
    readonly property var navItems: sheetMode ? sheetNavItems : wizardNavItems

    // The drawer's own "MIMIC" title row carries a Home button back to
    // the Start Menu (see NavDrawer.qml) instead of it being a regular
    // entry in the step list above -- it's a shortcut to character
    // load/new/delete, not a step in either the wizard or the sheet.
    // Called once from main.py right after appSettingsBridge is
    // assigned (that assignment happens post-engine.load(), same as
    // every other bridge here -- see the property block's comment
    // above -- so this can't just run from Component.onCompleted).
    // Applies the app's own remembered theme (Start Menu / mid-wizard,
    // independent of any character's own char["theme"]) before the
    // Start Menu is ever shown, matching ui_desktop's constructor-time
    // fix in main_window.py.
    function applyStartupTheme() {
        Theme.applyTheme(appSettingsBridge.theme)
    }

    function goToStartMenu() {
        characterActive = false
        // Revert away from whatever character theme was active back to
        // the app's own remembered default -- same reasoning as
        // ui_desktop's _go_menu().
        Theme.applyTheme(appSettingsBridge.theme)
        stackView.replace(screenComp(startMenuComp))
        drawer.close()
    }

    // Entry point for the drawer's Home button -- goToStartMenu() itself
    // stays a plain, unconditional navigation (used elsewhere after a
    // save/load already completes), but jumping to it straight from
    // mid-wizard or an open sheet used to silently discard every
    // unsaved edit with no warning at all. saveLoadBridge owns the
    // shared character dict's "has this changed since the last load/
    // save" snapshot, so it's asked fresh here rather than cached --
    // this only ever runs right when the player taps Home.
    function requestGoToStartMenu() {
        leaveCharacterThen(goToStartMenu, "Exit")
    }
    // Before the open character is left or replaced (Home, another one
    // opened or imported): its unsaved changes are asked about first --
    // save, discard or stay. `then` runs once they're saved or discarded;
    // `verb` words the buttons ("Save & Exit", "Save & Open").
    property var unsavedThen: null
    property string unsavedVerb: "Exit"
    function leaveCharacterThen(then, verb) {
        // (at the start menu no character is open: one whose changes were
        // discarded on the way there isn't asked about a second time)
        var atStart = stackView.currentItem !== null && stackView.currentItem.isStartMenu === true
        if (!atStart && saveLoadBridge.hasUnsavedChanges()) {
            unsavedThen = then
            unsavedVerb = verb || "Exit"
            unsavedChangesDialog.open()
        } else {
            then()
        }
    }
    // Save & Export's own list: open another saved character in place of
    // this one, straight to its sheet (as the start menu does)
    function requestOpenCharacter(filepath) {
        leaveCharacterThen(function() {
            saveLoadDialog.close()
            loadCharacterIntoSheet(filepath)
        }, "Open")
    }

    // Start Menu / wizard-completion actions -- kept here (rather than
    // inline in StartMenuScreen.qml/EquipmentScreen.qml) since they
    // touch multiple bridges plus the StackView, none of which those
    // screens should need direct Component-id access to. Each one
    // calls sheetBridge.refresh() so `sheetMode` above (and anything
    // else reading CharacterSheetBridge) reflects the new state
    // immediately -- it's a live Python property, but its notify
    // signal only fires when something tells that bridge's own
    // CharacterController to refresh, not just because a DIFFERENT
    // bridge mutated the shared character dict.
    function startNewCharacter() {
        characterActive = false
        saveLoadBridge.newCharacter()
        wizardBridge.reset()
        sheetBridge.refresh()
        stackView.replace(screenComp(raceListComp))
    }
    function loadCharacterIntoSheet(filepath) {
        // A saved character is already complete (confirmRace()/
        // confirmClass()/etc. all require a valid state to save at
        // all), so loading one goes straight to the sheet rather than
        // back through the wizard.
        if (saveLoadBridge.loadCharacterFrom(filepath))
            showLoadedCharacter()
    }
    // After a character is loaded (a save, an imported file or PDF sheet):
    // straight to its sheet, in its own theme.
    function showLoadedCharacter() {
        sheetBridge.refresh()
        // A save from before "theme" existed (or one that
        // otherwise never went through finishCharacterCreation's
        // stamp below) has no theme of its own recorded yet --
        // stamp whatever's currently active rather than silently
        // adopting a later app-level default change next time.
        sheetBridge.stampThemeIfMissing(Theme.currentThemeName)
        Theme.applyTheme(sheetBridge.theme)
        Theme.applyFontScale(sheetBridge.fontScale)
        // (what the app put right on the way in isn't a change you made:
        // "nothing's unsaved" starts from here)
        saveLoadBridge.settleLoaded()
        characterActive = true
        stackView.replace(screenComp(sheetComp))
    }
    function finishCharacterCreation() {
        if (wizardBridge.finish()) {
            sheetBridge.refresh()
            // First time this character is shown -- it has no theme of
            // its own yet, so it inherits whatever was active during
            // the wizard (the app-level default, unless changed
            // mid-wizard) and keeps that from here on, independent of
            // any later app-level default change.
            sheetBridge.stampThemeIfMissing(Theme.currentThemeName)
            Theme.applyTheme(sheetBridge.theme)
            Theme.applyFontScale(sheetBridge.fontScale)
            characterActive = true
            stackView.replace(screenComp(sheetComp))
            saveLoadBridge.autoSave()      // a new character is saved straight away
            return true
        }
        return false
    }

    // Wizard step-to-step "Next" navigation -- each screen's own
    // confirm button calls the matching one of these on success,
    // rather than popping back to a list or just sitting still. Named
    // per-destination (instead of one generic "advance" helper) so
    // each screen states in plain text which step it's headed to.
    function advanceToAbilities() { wizardBridge.reach(1); stackView.replace(screenComp(abilitiesComp)) }
    function advanceToClass() { wizardBridge.reach(2); stackView.replace(screenComp(classComp)) }
    // a class with nothing to pick at level 1 goes straight on to its gear
    function advanceToChoices() {
        if (!wizardBridge.hasLevel1()) { advanceToEquipment(); return }
        wizardBridge.reach(3); stackView.replace(screenComp(choicesComp))
    }
    function advanceToEquipment() { wizardBridge.reach(4); stackView.replace(screenComp(equipmentComp)) }
    function advanceToSummary() { wizardBridge.reach(5); stackView.replace(screenComp(summaryComp)) }
    // a wizard step by number (the Summary's edit buttons, Back)
    function goToWizardStep(i) {
        var comps = [raceListComp, abilitiesComp, classComp, choicesComp, equipmentComp, summaryComp]
        if (i === 3 && !wizardBridge.hasLevel1()) i = 2
        stackView.replace(screenComp(comps[i]))
    }
    // Another sheet page, scrolled to one of its sections -- as the menu's
    // section entries do (e.g. the Choices page's Spells to learn card to
    // the Spells page's Add a Spell list)
    function openSheetSection(screen, sectionName) {
        window.pendingScrollSection = sectionName
        stackView.replace(screenComp(screen))
    }

    // ── Search (the menu's Search page, SearchScreen.qml) ─────────────
    function openSearch() {
        drawer.close()
        searchDialog.open()
    }
    // A search box on the page being opened, and what to type in it --
    // filled once the page has settled (see the Connections below)
    property var pendingFind: null
    function findChildNamed(item, name) {
        if (!item) return null
        if (item.objectName === name) return item
        var kids = item.children || []
        for (var i = 0; i < kids.length; ++i) {
            var hit = findChildNamed(kids[i], name)
            if (hit) return hit
        }
        return null
    }
    function sheetScreenFor(label) {
        var items = window.sheetNavItems
        for (var i = 0; i < items.length; ++i)
            if (items[i].label === label) return items[i].screen
        return null
    }
    // Whether a result has somewhere to go: a feat you don't have isn't
    // on your sheet, nor a spell the browser won't list (another class's,
    // too high a level)
    function searchCanGo(entry) {
        if (entry.to === "feat") return false      // not on your sheet
        if (entry.to !== "spell:browser") return true
        return sheetBridge.searchAddableSpells(entry.name, -1, "All Classes")
                   .some(function(r) { return r.name === entry.name })
    }
    // Where a result lives (core/search.py's `to`), as desktop's go_to():
    // its page, scrolled to its part, its name typed in that part's box.
    // A condition or a feat you don't have shows its details instead
    // (`fromDetails`: its details page's own button, which goes anyway).
    function searchGo(entry, fromDetails) {
        var to = entry.to || ""
        var si = searchDialog.loadedItem
        if (!searchCanGo(entry) || (!fromDetails && (to === "condition" || to === "feat"))) {
            if (si) si.showDetails(entry)
            return
        }
        searchDialog.close()
        function open(label, section, field) {
            window.pendingFind = field ? { field: field, text: entry.name } : null
            openSheetSection(sheetScreenFor(label), section || "")
        }
        if (to.indexOf("tab:") === 0) open(to.slice(4))
        else if (to === "do:rest") startRest("short")
        else if (to === "do:dice") diceRollerDialog.open()
        else if (to === "do:settings") settingsDialog.open()
        else if (to === "do:export") { saveLoadDialog.open(); window.saveLoadBridge.refresh() }
        else if (to === "do:levelup") open("Choices")
        else if (to.indexOf("action:") === 0) {
            var tab = to.slice(7)
            open("Actions", tab === "Other" ? "Passive / Other" : tab)
        }
        else if (to === "spell:mine") open("Spells", "Known Spells")
        else if (to === "spell:browser") open("Spells", "Add a Spell", "spellSearchField")
        else if (to === "item:mine") open("Inventory", "Inventory")
        else if (to === "item:equipment") open("Inventory", "Add Equipment", "eqSearchField")
        else if (to === "item:magic") open("Inventory", "Add a Magic Item", "miSearchField")
        else if (to === "feature" || to === "feat") open("Features", "", "featureFilter")
        else if (to === "condition") open("Combat")
        else if (to === "creature:mine") open("Creatures")
        else if (to === "creature:bestiary") {
            bestiaryDialog.open()
            // its stat block; Back is the list, found by its name
            Qt.callLater(function() {
                var bi = bestiaryDialog.loadedItem
                var field = findChildNamed(bi, "bestiarySearch")
                if (field) field.text = entry.name
                if (bi) bi.shown = entry.name
            })
        }
    }
    // App-level destinations, not character-creation steps -- each
    // opens as a full-page modal dialog (see the MFullPageDialog
    // instances below) on top of whatever step screen is showing,
    // rather than a StackView navigation that would replace it. Laid
    // out as a 2x2 tile grid in the drawer's own bottom section.
    readonly property var utilityNavItems: [
        { label: "Dice Roller", icon: "dice", enabled: true, onOpen: function() { diceRollerDialog.open() } },
        { label: "Bestiary", icon: "paw", enabled: true, onOpen: function() { bestiaryDialog.open() } },
        { label: "Settings", icon: "settings", enabled: true, onOpen: function() { settingsDialog.open() } },
        { label: "Reference", icon: "features", enabled: true, onOpen: function() { referenceDialog.open() } },
        { label: "Save & Export", icon: "save", enabled: true, onOpen: function() { saveLoadDialog.open(); window.saveLoadBridge.refresh() } },
        { label: "Credits", icon: "credits", enabled: true, onOpen: function() { creditsDialog.open() } },
    ]

    Popup {
        id: unsavedChangesDialog
        objectName: "unsavedChangesDialog"
        modal: true
        focus: true
        width: 300
        anchors.centerIn: parent
        background: Rectangle { color: Theme.surf; radius: 12; border.color: Theme.border }
        Overlay.modal: Rectangle { color: Theme.scrim }

        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Label {
                text: "Unsaved Changes"
                color: Theme.gold
                font.pixelSize: Theme.fsBody
                font.bold: true
            }
            Label {
                text: "This character has changes that haven't been saved yet. Leaving now will lose them."
                color: Theme.text2
                font.pixelSize: Theme.fsSmall
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            MButton {
                objectName: "unsavedSaveAndExitButton"
                Layout.fillWidth: true
                text: "Save & " + window.unsavedVerb
                onClicked: {
                    if (saveLoadBridge.saveCharacter()) {
                        unsavedChangesDialog.close()
                        var then = window.unsavedThen || goToStartMenu
                        window.unsavedThen = null
                        then()
                    }
                    // On failure saveLoadBridge already raised its own
                    // error (see errorMessage/toastRequested) -- leave
                    // the dialog open so the player can fix it (most
                    // likely an incomplete-wizard validation failure)
                    // or fall back to Discard/Cancel instead.
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                MButton {
                    objectName: "unsavedDiscardButton"
                    Layout.fillWidth: true
                    primary: false
                    text: "Discard & " + window.unsavedVerb
                    onClicked: {
                        // (discarded on purpose: their backup goes too, or
                        // they'd be offered back next time)
                        saveLoadBridge.discardBackup()
                        unsavedChangesDialog.close()
                        var then = window.unsavedThen || goToStartMenu
                        window.unsavedThen = null
                        then()
                    }
                }
                MButton {
                    objectName: "unsavedCancelButton"
                    Layout.fillWidth: true
                    primary: false
                    text: "Cancel"
                    onClicked: unsavedChangesDialog.close()
                }
            }
        }
    }

    // ── Unsaved-changes backups ─────────────────────────────────────────
    // While the open character has unsaved changes, a backup of it is kept
    // beside its save: whenever the app is left (Android can clear it out
    // of memory at any time once it's in the background) and every minute
    // besides. A save or a deliberate discard removes it. If the app ends
    // any other way, opening the character next time offers the changes
    // back (restoreBackupDialog). bridge/save_load.py, core/save_load.py --
    // the same as desktop.
    Connections {
        target: Qt.application
        function onStateChanged() {
            if (Qt.application.state !== Qt.ApplicationActive && window.characterActive && window.saveLoadBridge)
                window.saveLoadBridge.backupIfUnsaved()
        }
    }
    Timer {
        interval: 60000
        repeat: true
        running: window.characterActive
        onTriggered: if (window.saveLoadBridge) window.saveLoadBridge.backupIfUnsaved()
    }
    Connections {
        target: window.saveLoadBridge
        function onBackupFound(who, when) {
            restoreBackupDialog.who = who
            restoreBackupDialog.when = when
            restoreBackupDialog.open()
        }
    }
    Dialog {
        id: restoreBackupDialog
        objectName: "restoreBackupDialog"
        property string who: ""
        property string when: ""
        function finish(restore) {
            close()
            if (saveLoadBridge.finishLoad(restore)) {
                saveLoadDialog.close()
                showLoadedCharacter()
            }
        }
        parent: Overlay.overlay
        modal: true
        focus: true
        closePolicy: Popup.NoAutoClose
        width: Math.min(parent ? parent.width - 32 : 320, 340)
        anchors.centerIn: parent
        background: Rectangle { color: Theme.surf; radius: 12; border.color: Theme.border }
        Overlay.modal: Rectangle { color: Theme.scrim }
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Label {
                text: "Unsaved Changes Found"
                color: Theme.gold
                font.pixelSize: Theme.fsBody
                font.bold: true
            }
            Label {
                objectName: "restoreBackupText"
                text: restoreBackupDialog.who + " has changes"
                      + (restoreBackupDialog.when.length > 0 ? " from " + restoreBackupDialog.when : "")
                      + " that were never saved. Restore them?"
                color: Theme.text2
                font.pixelSize: Theme.fsSmall
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            MButton {
                objectName: "restoreBackupYes"
                Layout.fillWidth: true
                text: "Restore"
                onClicked: restoreBackupDialog.finish(true)
            }
            MButton {
                objectName: "restoreBackupNo"
                Layout.fillWidth: true
                primary: false
                text: "Discard"
                onClicked: restoreBackupDialog.finish(false)
            }
        }
    }

    MFullPageDialog {
        id: settingsDialog
        objectName: "settingsDialog"
        dialogTitle: "Settings"
        contentSource: Qt.resolvedUrl("SettingsScreen.qml")
    }
    MFullPageDialog {
        id: saveLoadDialog
        objectName: "saveLoadDialog"
        dialogTitle: "Save & Export"
        contentSource: Qt.resolvedUrl("SaveLoadScreen.qml")
    }
    MFullPageDialog {
        id: diceRollerDialog
        objectName: "diceRollerDialog"
        dialogTitle: "Dice Roller"
        contentSource: Qt.resolvedUrl("DiceRollerScreen.qml")
    }
    MFullPageDialog {
        id: bestiaryDialog
        objectName: "bestiaryDialog"
        dialogTitle: "Bestiary"
        contentSource: Qt.resolvedUrl("BestiaryScreen.qml")
    }
    MFullPageDialog {
        id: searchDialog
        objectName: "searchDialog"
        dialogTitle: "Search"
        contentSource: Qt.resolvedUrl("SearchScreen.qml")
        onOpened: if (loadedItem) loadedItem.begin()
    }
    MFullPageDialog {
        id: referenceDialog
        objectName: "referenceDialog"
        dialogTitle: "Reference"
        contentSource: Qt.resolvedUrl("ReferenceScreen.qml")
    }
    MFullPageDialog {
        id: creditsDialog
        objectName: "creditsDialog"
        dialogTitle: "Credits"
        contentSource: Qt.resolvedUrl("CreditsScreen.qml")
    }

    // ── Effects still on from last time ─────────────────────────────
    // A saved character opened again with effects a short rest would
    // end (Rage, Bladesong, a potion's hour...): have they ended? The
    // ticked ones end (core/action_use.py leftover_effects). Every way
    // of opening a save ends in characterLoaded, and the question comes
    // once per open.
    function askLeftoverEffects() {
        if (!sheetBridge)
            return
        var left = sheetBridge.takeLeftoverEffects()
        if (left.length > 0) {
            leftoverDialog.effects = left
            leftoverDialog.open()
        }
    }
    Connections {
        target: saveLoadBridge
        function onCharacterLoaded() { Qt.callLater(window.askLeftoverEffects) }
    }
    Dialog {
        id: leftoverDialog
        objectName: "leftoverDialog"
        property var effects: []
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(parent ? parent.width - 32 : 360, 360)
        padding: 16
        background: Rectangle { color: Theme.surf; radius: 12; border.color: Theme.border }
        Overlay.modal: Rectangle { color: Theme.scrim }
        contentItem: ColumnLayout {
            spacing: 10
            Label {
                text: "Effects still on"
                color: Theme.gold2
                font.pixelSize: Theme.fsHead
                font.bold: true
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            Label {
                text: "These were on when this character was last saved. Have they ended? Untick any that are still going."
                color: Theme.text
                font.pixelSize: Theme.fsBody
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            Repeater {
                id: leftoverRepeater
                model: leftoverDialog.effects
                delegate: MCheckBox {
                    objectName: "leftover_" + modelData
                    text: modelData
                    checked: true
                    Layout.fillWidth: true
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                MButton {
                    Layout.fillWidth: true
                    primary: false
                    text: "Keep all"
                    onClicked: leftoverDialog.close()
                }
                MButton {
                    id: leftoverEndButton
                    objectName: "leftoverEnd"
                    Layout.fillWidth: true
                    text: "End ticked"
                    onClicked: {
                        var names = []
                        for (var i = 0; i < leftoverRepeater.count; i++) {
                            var box = leftoverRepeater.itemAt(i)
                            if (box && box.checked)
                                names.push(box.text)
                        }
                        sheetBridge.endEffects(names)
                        leftoverDialog.close()
                    }
                }
            }
        }
    }

    // The one-time note the first time either immersive effect shows
    MFullPageDialog {
        id: immersivePrompt
        objectName: "immersivePrompt"
        dialogTitle: "Immersive Effects"
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 14
            Label {
                Layout.fillWidth: true
                text: appSettingsBridge ? appSettingsBridge.immersiveInfo("prompt").what : ""
                color: Theme.text; font.pixelSize: Theme.fsBody; wrapMode: Text.WordWrap
            }
            Repeater {
                model: ["health", "exhaustion"]
                delegate: ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    readonly property var info: appSettingsBridge ? appSettingsBridge.immersiveInfo(modelData) : ({})
                    RowLayout {
                        Layout.fillWidth: true
                        Label { Layout.fillWidth: true; text: info.name || ""; color: Theme.text; font.pixelSize: Theme.fsBody; font.bold: true; wrapMode: Text.WordWrap }
                        Label {
                            text: appSettingsBridge ? (modelData === "health" ? appSettingsBridge.immersiveHealth : appSettingsBridge.immersiveExhaustion) : ""
                            color: Theme.text; font.pixelSize: Theme.fsBody; font.bold: true
                        }
                        MButton { primary: false; height: 32; text: "Change"; onClicked: { immersivePicker.kind = modelData; immersivePicker.open() } }
                    }
                    Label { Layout.fillWidth: true; text: info.what || ""; color: Theme.text2; font.pixelSize: Theme.fsSmall; wrapMode: Text.WordWrap }
                }
            }
            Label {
                Layout.fillWidth: true
                text: appSettingsBridge ? appSettingsBridge.immersiveInfo("health").reduced : ""
                color: Theme.text3; font.pixelSize: Theme.fsSmall; wrapMode: Text.WordWrap
            }
            MButton { text: "Done"; Layout.alignment: Qt.AlignRight; onClicked: immersivePrompt.close() }
            Item { Layout.fillHeight: true }
        }
    }
    MPickerDialog {
        id: immersivePicker
        property string kind: "health"
        dialogTitle: kind === "health" ? "Immersive Health" : "Immersive Exhaustion"
        options: appSettingsBridge ? appSettingsBridge.immersiveModes : []
        onPicked: (value) => appSettingsBridge.setImmersive(kind, value)
    }

    RestFlowDialog { id: restFlowDialog; sheetBridge: window.sheetBridge }
    function startRest(restType) { restFlowDialog.start(restType) }

    header: ToolBar {
        id: topBar
        Material.background: window.creatorNamed ? "#3a2e05" : Theme.surf

        // On a character's sheet the bar is their health bar (desktop's
        // menu bar is too; Settings turns it off): it fills from the left
        // with current HP -- green, amber below half, red below a quarter,
        // purple for a beast form's own -- then temp HP in teal.
        readonly property bool showHealth: !!(appSettingsBridge && appSettingsBridge.menuHealthBar
                                              && sheetBridge && sheetBridge.hasCharacter
                                              && stackView.currentItem && stackView.currentItem.sheetBridge !== undefined
                                              && sheetBridge.maxHp > 0)
        readonly property bool beast: !!(sheetBridge && sheetBridge.wildShapeActive)
        readonly property int hp: Math.max(0, sheetBridge ? sheetBridge.currentHp : 0)
        readonly property int temp: Math.max(0, sheetBridge ? sheetBridge.tempHp : 0)
        readonly property int whole: Math.max(1, Math.max(sheetBridge ? sheetBridge.maxHp : 1, hp + temp))
        readonly property color hpColour: beast ? Theme.purple
                                          : hp * 100 / Math.max(1, sheetBridge ? sheetBridge.maxHp : 1) > 50 ? Theme.green
                                          : hp * 100 / Math.max(1, sheetBridge ? sheetBridge.maxHp : 1) > 25 ? Theme.amber : Theme.crimson
        readonly property color base: window.creatorNamed ? "#3a2e05" : Theme.surf
        function _over(c) { return Qt.tint(base, Qt.rgba(c.r, c.g, c.b, 0.4)) }
        // the title's ink stays readable (4.5:1) over the fill and the rest
        function ink(want) {
            if (!showHealth) return want
            var bgs = [base, _over(hpColour), _over(Theme.teal)]
            var picks = [want, Theme.text, Theme.bg]
            var best = want, bestMin = 0
            for (var i = 0; i < picks.length; i++) {
                var worst = 99
                for (var j = 0; j < bgs.length; j++) worst = Math.min(worst, Theme.contrast(picks[i], bgs[j]))
                if (worst >= 4.5) return picks[i]
                if (worst > bestMin) { best = picks[i]; bestMin = worst }
            }
            return best
        }
        Row {
            objectName: "topBarHealth"
            visible: topBar.showHealth
            anchors.fill: parent
            z: -1
            Rectangle {
                objectName: "topBarHealthFill"
                height: parent.height
                width: parent.width * topBar.hp / topBar.whole
                color: topBar._over(topBar.hpColour)
            }
            Rectangle {
                height: parent.height
                width: parent.width * topBar.temp / topBar.whole
                color: topBar._over(Theme.teal)
            }
        }

        ToolButton {
            id: hamburgerButton
            objectName: "hamburgerButton"
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            anchors.leftMargin: 4
            width: 44
            height: 44
            onClicked: drawer.open()

            // Pending level-up choices: a pulsing dot on the menu button,
            // since the drawer's own pulsing Choices row is hidden until
            // it's opened. Not shown on the Choices screen itself --
            // the player is already there.
            MPulseDot {
                objectName: "hamburgerPulse"
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.rightMargin: -2
                anchors.topMargin: 2
                diameter: 8
                running: window.choicesPending
                         && !(stackView.currentItem && stackView.currentItem.isChoicesScreen === true)
            }

            // Drawn instead of a "☰" text glyph -- that Unicode symbol
            // (U+2630) isn't covered by every Android device's font
            // stack (confirmed missing on a real device, unlike true
            // emoji glyphs elsewhere in this app, which ride Android's
            // universal Noto Color Emoji font). Three plain bars can
            // never fail to render since they don't depend on any font.
            // (The button sizes its contentItem to fill it, so the bars are
            // centred inside an Item -- a bare Column sat top-left, above
            // the title's centre line.)
            contentItem: Item {
                Column {
                    anchors.centerIn: parent
                    spacing: 4
                    Repeater {
                        model: 3
                        Rectangle {
                            width: 22
                            height: 2
                            radius: 1
                            color: topBar.ink(Theme.text)
                        }
                    }
                }
            }
        }
        Label {
            // Centered on the whole bar (not just the space left of the
            // hamburger button), same as a standard mobile app bar.
            anchors.centerIn: parent
            text: stackView.currentItem && stackView.currentItem.screenTitle
                  ? stackView.currentItem.screenTitle : "MIMIC"
            color: topBar.ink(window.creatorNamed ? "#f5cc50" : Theme.gold2)
            font.pixelSize: Theme.fsHead
            font.bold: true
            elide: Text.ElideRight
            width: Math.min(implicitWidth, parent.width - 2 * (hamburgerButton.width + 16))
            horizontalAlignment: Text.AlignHCenter
        }
    }

    NavDrawer {
        id: drawer
        height: window.height
        items: window.navItems
        utilityItems: window.utilityNavItems
        showSearch: window.sheetMode
        onItemSelected: (screen) => {
            if (screen) {
                stackView.replace(screenComp(screen))
            }
            drawer.close()
        }
        onSectionSelected: (screen, sectionName) => {
            window.pendingScrollSection = sectionName
            if (screen) {
                stackView.replace(screenComp(screen))
            }
            drawer.close()
        }
    }

    StackView {
        id: stackView
        anchors.fill: parent
        // Immersive Exhaustion: the page moves in to fit inside the frame
        anchors.margins: window.frameInset
        initialItem: screenComp(startMenuComp)
    }

    // ── Immersive Health & Immersive Exhaustion (core/immersive.py) ─────
    // Checked a few times a second while a character's sheet is open, so
    // every way HP or exhaustion changes is picked up. Off the sheet
    // (Start Menu, wizard) both effects are off.
    property real frameInset: 0
    property int frameLevel: 0
    property string frameSetting: "Off"
    property real healthFade: 0
    property bool healthAnimate: true
    Behavior on healthFade {
        enabled: window.healthAnimate
        NumberAnimation { duration: 500; easing.type: Easing.InOutQuad }
    }
    // the theme only repaints in 1/40 steps, so an easing colour change
    // costs a dozen repaints rather than one every frame
    onHealthFadeChanged: {
        var q = Math.round(healthFade * 40) / 40
        if (Math.abs(q - Theme.fade) > 0.001) Theme.fade = q
    }
    Timer {
        interval: 200; running: true; repeat: true
        onTriggered: {
            var on = window.characterActive && window.sheetMode
            var st = on ? sheetBridge.immersiveState() : null
            window.healthAnimate = !st || st.health === "Full"
            window.healthFade = st ? st.fade : 0
            window.frameLevel = st ? st.level : 0
            window.frameSetting = st ? st.exhaustion : "Off"
            window.frameInset = st ? st.inset : 0
            if (st && !st.promptSeen && (st.fade > 0 || st.level > 0)) {
                sheetBridge.markImmersivePromptSeen()
                immersivePrompt.open()
            }
        }
    }
    // The frame itself: drawn by the same painter as the desktop's
    // (bridge/immersive.py), over the page area, letting every touch through.
    Image {
        id: immersiveFrame
        anchors.fill: parent
        visible: window.frameLevel > 0
        source: visible ? "image://immersive/" + window.frameLevel + "/" + window.frameSetting + "/"
                          + Math.round(width) + "x" + Math.round(height) + "/" + Screen.devicePixelRatio : ""
        fillMode: Image.Stretch
        smooth: true
        cache: false
        // a new frame fades in (not on Reduced)
        onSourceChanged: if (visible && window.frameSetting === "Full") frameFadeIn.restart()
        NumberAnimation { id: frameFadeIn; target: immersiveFrame; property: "opacity"; from: 0; to: 1; duration: 350 }
    }

    // Consumes pendingScrollSection once the page StackView just
    // navigated to has actually finished its push/pop transition (same
    // "wait for busy to clear" timing established for tests -- the new
    // page's Flickable/Repeaters aren't laid out yet while busy).
    Connections {
        target: stackView
        function onBusyChanged() {
            if (stackView.busy || (window.pendingScrollSection === "" && !window.pendingFind)) {
                return
            }
            var target = window.pendingScrollSection
            var find = window.pendingFind
            window.pendingScrollSection = ""
            window.pendingFind = null
            var page = stackView.currentItem
            // a search's name in the page's own box first: the list it
            // filters is then the right length to scroll through
            if (find) {
                var field = window.findChildNamed(page, find.field)
                if (field) field.text = find.text
            }
            if (target !== "" && page && typeof page.scrollToSection === "function") {
                Qt.callLater(function() { page.scrollToSection(target) })
            }
        }
    }

    // App-wide toast, reachable from any screen (drawer rest actions,
    // Save/Load, PDF export). Styling matches ui_desktop's
    // CharacterSheet._toast() exactly: SURF2 background, GOLD text, a
    // semi-transparent AMBER border -- same notification look on both
    // platforms even though the widget toolkits are unrelated.
    function showToast(message) {
        appToastLabel.text = message
        appToast.visible = true
        // long enough to read: longer messages stay up longer
        appToastTimer.interval = Math.min(9000, Math.max(3200, 55 * message.length))
        appToastTimer.restart()
    }

    // A shared rule needs an answer first -- how many ki, which slot, who a
    // spell is on, which weapon -- from whichever screen it came: the pick
    // goes back to the bridge, which carries on (Cancel leaves it undone)
    MOptionsDialog {
        id: actionQuestionDialog
        objectName: "actionQuestionDialog"
        onPicked: (key) => window.sheetBridge.answerActionQuestion(key)
    }
    // the same question with a long list of answers: searchable
    MPickerDialog {
        id: actionPickerDialog
        objectName: "actionPickerDialog"
        property bool answered: false
        onPicked: (value) => { answered = true; window.sheetBridge.answerActionQuestion(value) }
        onClosed: if (!answered) window.sheetBridge.answerActionQuestion("")
    }
    // After an attack roll (core/attacks.py attack_report, the same as
    // desktop's dialog), top to bottom:
    //   the roll: a card with the total, big; a bar down its left side says
    //   what it was (gold a critical, red a natural 1)
    //   ON A HIT: the damage and what's on now, each with its type and where
    //   it's from; a next-hit effect it used up can be marked here
    //   ADD TO THE ROLL / IF IT MISSES (a check's ADD TO THIS CHECK / IF IT
    //   FAILS): right under the roll, each with an Add button -- it's paid
    //   for and rolled there and then (sheetBridge.addToRoll), and the roll
    //   comes back with its new total (attackReport with "update": ticks stay)
    //   YOU CAN ADD / ALSO THIS TURN: choices with their costs, only what you
    //   can pay for now -- tap a row to pick it (its border turns gold). One
    //   pick per group (a Divine Smite slot); undead or fiend needs a smite.
    // Add pays for the picks through the bridge, which asks if there's more to choose.
    Dialog {
        id: attackDialog
        objectName: "attackDialog"
        property string heading: ""
        property var report: ({})
        property var options: []
        property var ticked: ({})
        // a check or save (core/checks.py): Done takes it, and closing the
        // dialog any other way takes it with nothing added
        property bool taken: false
        readonly property bool isCheck: report.kind === "check"
        readonly property var roll: report.roll || ({})
        onClosed: if (isCheck && !taken) { taken = true; window.sheetBridge.takeCheckOptions([]) }
        function optionByKey(k) {
            for (var i = 0; i < options.length; i++) if (options[i].key === k) return options[i]
            return null
        }
        function groupPicked(g) {
            for (var k in ticked) {
                var o = optionByKey(k)
                if (ticked[k] && o && o.group === g) return true
            }
            return false
        }
        function isLive(o) { return !o.needs || groupPicked(o.needs) }
        function isOn(o) { return ticked[o.key] === true && isLive(o) }
        function toggle(o) {
            var t = Object.assign({}, ticked)
            var now = !t[o.key]
            if (now && o.group)
                for (var i = 0; i < options.length; i++)
                    if (options[i].group === o.group) t[options[i].key] = false
            t[o.key] = now
            ticked = t
        }
        function pickedKeys() {
            var out = []
            for (var i = 0; i < options.length; i++)
                if (isOn(options[i])) out.push(options[i].key)
            return out
        }
        function section(name) { return options.filter(function(o) { return o.section === name }) }
        function sectionsNow(now) {
            return (report.sections || []).filter(function(x) { return (x.now === true) === now })
        }
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(parent ? parent.width - 24 : 360, 400)
        height: Math.min(attackCol.implicitHeight + 32, (parent ? parent.height : 800) - 72)
        padding: 16
        background: Rectangle { color: Theme.bg; radius: 12; border.color: Theme.border }
        Overlay.modal: Rectangle { color: Theme.scrim }
        contentItem: Flickable {
            clip: true
            contentHeight: attackCol.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            ColumnLayout {
                id: attackCol
                width: parent.width
                spacing: 10
                Label {
                    text: attackDialog.heading
                    color: Theme.gold2
                    font.pixelSize: Theme.fsHead
                    font.bold: true
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
                // the plain text, for anything reading the dialog
                Label { objectName: "attackMessage"; visible: false; text: attackDialog.report.message || "" }

                // the roll: the total, how it was made, what it hits
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: rollRow.implicitHeight + 22
                    radius: 8
                    color: Theme.surf
                    border.color: Theme.border
                    Rectangle {
                        width: 4; radius: 2
                        anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 1 }
                        color: attackDialog.roll.crit ? Theme.gold : (attackDialog.roll.nat1 ? Theme.crimson2 : Theme.teal2)
                    }
                    RowLayout {
                        id: rollRow
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter
                                  leftMargin: 16; rightMargin: 12 }
                        spacing: 14
                        ColumnLayout {
                            spacing: 0
                            Label {
                                objectName: "attackTotal"
                                text: attackDialog.roll.total !== undefined ? String(attackDialog.roll.total) : ""
                                color: Theme.text
                                font.pixelSize: Theme.fsTitle + 8
                                font.bold: true
                                Layout.alignment: Qt.AlignHCenter
                            }
                            Label { text: attackDialog.report.total_label || "to hit"; color: Theme.text2
                                    font.pixelSize: Theme.fsSmall; Layout.alignment: Qt.AlignHCenter }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 3
                            Label {
                                text: attackDialog.roll.line || ""
                                color: Theme.text
                                font.pixelSize: Theme.fsBody
                                font.bold: true
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }
                            Label {
                                visible: (attackDialog.roll.note || "") !== ""
                                text: attackDialog.roll.note || ""
                                color: Theme.text2
                                font.pixelSize: Theme.fsSmall
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }
                            Label {
                                objectName: "attackVerdict"
                                text: attackDialog.roll.verdict || ""
                                color: Theme.text
                                font.pixelSize: Theme.fsBody
                                font.bold: attackDialog.roll.crit === true || attackDialog.roll.nat1 === true
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }
                        }
                    }
                }

                // ADD TO THE ROLL, then IF IT MISSES: each with its Add
                Repeater {
                    model: attackDialog.sectionsNow(true)
                    delegate: ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Label {
                            text: modelData.title
                            color: Theme.text2
                            font.pixelSize: Theme.fsSmall
                            font.bold: true
                            font.letterSpacing: 1
                        }
                        Repeater {
                            model: attackDialog.section(modelData.name)
                            delegate: MAttackOption {
                                Layout.fillWidth: true
                                opt: modelData
                                now: true
                                onAdd: window.sheetBridge.addToRoll(modelData.key)
                            }
                        }
                    }
                }

                // what to roll if it hits: the dice and type on the left,
                // where it's from on the right, what else it does under it
                Label {
                    visible: (attackDialog.report.hit || []).length > 0
                    text: attackDialog.report.hit_title || ""
                    color: Theme.text2
                    font.pixelSize: Theme.fsSmall
                    font.bold: true
                    font.letterSpacing: 1
                }
                Rectangle {
                    visible: (attackDialog.report.hit || []).length > 0
                    Layout.fillWidth: true
                    implicitHeight: hitCol.implicitHeight + 20
                    radius: 8
                    color: Theme.surf
                    border.color: Theme.border
                    ColumnLayout {
                        id: hitCol
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                        spacing: 8
                        Repeater {
                            model: attackDialog.report.hit || []
                            delegate: ColumnLayout {
                                objectName: "attackHitLine_" + modelData.source
                                Layout.fillWidth: true
                                spacing: 2
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10
                                    Label {
                                        text: modelData.dice === "" ? modelData.source
                                              : (index === 0 ? "" : (modelData.dice.charAt(0) === "-" ? "− " : "+ "))
                                                + modelData.dice.replace(/^-/, "") + " " + modelData.type
                                        color: Theme.text
                                        font.pixelSize: Theme.fsBody
                                        font.bold: true
                                        wrapMode: Text.WordWrap
                                        Layout.fillWidth: true
                                    }
                                    Label {
                                        visible: modelData.dice !== ""
                                        text: modelData.source
                                        color: Theme.text2
                                        font.pixelSize: Theme.fsSmall
                                        horizontalAlignment: Text.AlignRight
                                        wrapMode: Text.WordWrap
                                        Layout.maximumWidth: hitCol.width * 0.45
                                    }
                                }
                                Label {
                                    visible: (modelData.note || "") !== ""
                                    text: modelData.note || ""
                                    color: Theme.text2
                                    font.pixelSize: Theme.fsSmall
                                    wrapMode: Text.WordWrap
                                    Layout.fillWidth: true
                                }
                            }
                        }
                        Label {
                            visible: (attackDialog.report.attacks || "") !== ""
                            text: attackDialog.report.attacks || ""
                            color: Theme.text2
                            font.pixelSize: Theme.fsSmall
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                }

                // ADD TO THIS HIT, then WITH YOUR BONUS ACTION
                Repeater {
                    model: attackDialog.sectionsNow(false)
                    delegate: ColumnLayout {
                        property var rows: attackDialog.section(modelData.name)
                        Layout.fillWidth: true
                        spacing: 8
                        Label {
                            text: modelData.title
                            color: Theme.text2
                            font.pixelSize: Theme.fsSmall
                            font.bold: true
                            font.letterSpacing: 1
                        }
                        Repeater {
                            model: rows
                            delegate: ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                // the name over a block of choices (Divine Smite)
                                ColumnLayout {
                                    visible: (modelData.head || "") !== ""
                                    Layout.fillWidth: true
                                    Layout.topMargin: 4
                                    spacing: 1
                                    Label {
                                        text: modelData.head || ""
                                        color: Theme.text
                                        font.pixelSize: Theme.fsBody
                                        font.bold: true
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                    }
                                    Label {
                                        visible: (modelData.head_note || "") !== ""
                                        text: modelData.head_note || ""
                                        color: Theme.text2
                                        font.pixelSize: Theme.fsSmall
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                    }
                                }
                                MAttackOption {
                                    Layout.fillWidth: true
                                    opt: modelData
                                    picked: attackDialog.isOn(modelData)
                                    live: attackDialog.isLive(modelData)
                                    onClicked: attackDialog.toggle(modelData)
                                }
                            }
                        }
                    }
                }

                // Missed (Cancel on a critical hit, which can't miss) and It hit
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    spacing: 8
                    MButton {
                        objectName: "attackMissed"
                        visible: !attackDialog.isCheck
                        text: attackDialog.report.miss_button || "Missed"
                        primary: false
                        Layout.fillWidth: true
                        onClicked: {
                            var keys = attackDialog.pickedKeys()
                            attackDialog.close()
                            if (!attackDialog.roll.crit) window.sheetBridge.takeAttackOptions(keys, false)
                        }
                    }
                    MButton {
                        objectName: "attackHit"
                        visible: (attackDialog.report.hit_button || "") !== ""
                        text: attackDialog.report.hit_button || ""
                        Layout.fillWidth: true
                        onClicked: {
                            var keys = attackDialog.pickedKeys()
                            if (attackDialog.isCheck) {
                                attackDialog.taken = true
                                attackDialog.close()
                                window.sheetBridge.takeCheckOptions(keys)
                                return
                            }
                            attackDialog.close()
                            window.sheetBridge.takeAttackOptions(keys, true)
                        }
                    }
                }
            }
        }
    }
    // The portrait's menu and Move or zoom (tap the portrait on a sheet page)
    PortraitDialogs { id: portraitDialogs }
    function openPortraitMenu() { portraitDialogs.openMenu() }
    // A longer message to read (Green-Flame Blade's damage)
    MOptionsDialog {
        id: sheetMessageDialog
        objectName: "sheetMessageDialog"
        cancelText: "OK"
    }
    Connections {
        target: window.sheetBridge
        function onActionQuestion(title, question, options) {
            if (options.length > 12) {
                // a long list (a Polymorph's creature, a summon's): one to search
                actionPickerDialog.dialogTitle = question
                actionPickerDialog.options = options
                actionPickerDialog.answered = false
                actionPickerDialog.open()
                return
            }
            actionQuestionDialog.heading = title
            actionQuestionDialog.message = question
            actionQuestionDialog.options = options.map(function(o) { return {key: o, text: o} })
            actionQuestionDialog.open()
        }
        function onAttackReport(title, report) {
            // an Add on the roll: the same dialog, its new total; what's
            // ticked stays ticked
            if (report.update === true && attackDialog.visible) {
                var keep = ({})
                for (var i = 0; i < (report.options || []).length; i++) {
                    var k = report.options[i].key
                    if (attackDialog.ticked[k]) keep[k] = true
                }
                attackDialog.report = report
                attackDialog.options = report.options || []
                attackDialog.ticked = keep
                return
            }
            attackDialog.heading = title
            attackDialog.ticked = ({})
            attackDialog.taken = false
            attackDialog.report = report
            attackDialog.options = report.options || []
            attackDialog.open()
        }
        function onSheetMessage(title, text) {
            sheetMessageDialog.heading = title
            sheetMessageDialog.message = text
            sheetMessageDialog.options = []
            sheetMessageDialog.open()
        }
    }
    Connections {
        target: window.sheetBridge
        function onRestToastRequested(message) { window.showToast(message) }
        function onToastRequested(message) { window.showToast(message) }
        // level up/down and confirmed choices save the character quietly
        function onAutosaveRequested() { window.saveLoadBridge.autoSave() }
    }
    Connections {
        target: window.saveLoadBridge
        function onToastRequested(message) { window.showToast(message) }
    }
    Timer {
        id: appToastTimer
        interval: 3200
        onTriggered: appToast.visible = false
    }
    Rectangle {
        id: appToast
        // Popup/Drawer content paints through Qt Quick Controls' own
        // Overlay layer, which always renders above every ordinary
        // window Item regardless of z -- a toast fired while the
        // drawer or any dialog (Settings/Save-Load/spell detail/...)
        // is open was rendering fully hidden behind it. Reparenting
        // into that same Overlay layer (where the drawer/dialogs
        // themselves live) fixes that; z still orders it above them
        // there specifically, since Overlay children paint by z, not
        // just open-order.
        parent: Overlay.overlay
        visible: false
        anchors.top: parent.top
        anchors.topMargin: 8
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(parent.width - 32, 360)
        height: appToastLabel.implicitHeight + 20
        radius: 10
        color: Theme.surf2
        // plain text, the gold on the border (as desktop's toast)
        border.color: Theme.gold
        z: 10000
        Label {
            id: appToastLabel
            anchors.centerIn: parent
            width: parent.width - 24
            horizontalAlignment: Text.AlignHCenter
            color: Theme.text
            font.pixelSize: Theme.fsBody
            font.bold: true
            wrapMode: Text.WordWrap
        }
    }

    // Easter egg (matches ui_desktop's main_window.py exactly): typing
    // "cheese" anywhere pops a tiny cheese icon in the corner for 5
    // seconds. easterEggBridge is a QGuiApplication-level event filter
    // (see bridge/easter_eggs.py) so it fires regardless of which
    // control currently has focus, same reasoning as desktop's
    // app.installEventFilter(self).
    Connections {
        target: window.easterEggBridge
        function onCheeseTyped() {
            cheeseLabel.visible = true
            cheeseTimer.restart()
        }
    }
    Timer {
        id: cheeseTimer
        interval: 5000
        onTriggered: cheeseLabel.visible = false
    }
    MCheese {
        id: cheeseLabel
        parent: Overlay.overlay
        visible: false
        pixel: 3
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.topMargin: 46
        anchors.rightMargin: 18
        z: 10000
    }

    // Android hardware/gesture back button (delivered as a window close
    // request): close an open utility dialog first (Settings/Save-Load/
    // Dice Roller/Credits -- same as tapping its own X), then pop real
    // navigation history (e.g. Race List -> Race Detail), otherwise
    // toggle the drawer open/closed. Never lets the window actually
    // close from here -- there's no "nothing left to do" case yet since
    // the drawer is always reachable.
    onClosing: (close) => {
        close.accepted = false
        // (a question that's up comes first: "restore?" needs its answer,
        // and back is Cancel for "unsaved changes")
        if (restoreBackupDialog.opened) return
        if (unsavedChangesDialog.opened) { unsavedChangesDialog.close(); return }
        if (settingsDialog.opened) { settingsDialog.close(); return }
        if (saveLoadDialog.opened) { saveLoadDialog.close(); return }
        if (diceRollerDialog.opened) { diceRollerDialog.close(); return }
        if (bestiaryDialog.opened) {
            // back from a stat block goes to the list first
            var bi = bestiaryDialog.loadedItem
            if (bi && bi.shown !== "") bi.shown = ""
            else bestiaryDialog.close()
            return
        }
        if (searchDialog.opened) {
            // back from a result's details goes to the results first
            var si = searchDialog.loadedItem
            if (si && si.shown !== null) si.shown = null
            else searchDialog.close()
            return
        }
        if (creditsDialog.opened) { creditsDialog.close(); return }
        if (stackView.depth > 1) {
            stackView.pop()
        } else {
            drawer.opened ? drawer.close() : drawer.open()
        }
    }
}
