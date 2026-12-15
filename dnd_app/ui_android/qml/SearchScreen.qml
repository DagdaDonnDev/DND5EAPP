import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Mimic

// Content for the Search MFullPageDialog (see App.qml), opened from the
// top of the menu: one box that finds anything on the sheet or in the
// books -- a spell, an action, an item, a feature or feat, a condition,
// a creature, or a page -- the same as desktop's Ctrl+K (core/search.py).
// A tap goes there (App.qml's searchGo); the magnifying glass, or press
// and hold, shows its details here, and Back returns to the results.
Item {
    id: root
    readonly property QtObject sheetBridge: Window.window ? Window.window.sheetBridge : null
    property var rows: []
    property var shown: null            // the result whose details are open
    property var info: ({})
    property bool canGo: true           // its details page offers Go there
    anchors.fill: parent

    // as the page opens: everything listed afresh, the box empty and ready
    function begin() {
        shown = null
        if (sheetBridge) sheetBridge.startSearch()
        box.text = ""
        rows = []
        box.forceActiveFocus()
    }
    function refresh() {
        rows = sheetBridge ? sheetBridge.searchEverywhere(box.text) : []
        list.positionViewAtBeginning()
    }
    function showDetails(entry) {
        if (entry.kind === "page") { Window.window.searchGo(entry); return }
        info = sheetBridge.searchDetails(entry)
        canGo = Window.window.searchCanGo(entry)
        shown = entry
    }
    Timer { id: typing; interval: 150; onTriggered: root.refresh() }

    readonly property int found: rows.filter(r => !r.heading).length

    // ── the results ───────────────────────────────────────────────────
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        visible: root.shown === null

        MTextField {
            id: box
            objectName: "searchEverywhereField"
            Layout.fillWidth: true
            placeholderText: "Spells, actions, items, features, creatures…"
            inputMethodHints: Qt.ImhNoPredictiveText
            onTextChanged: typing.restart()
            onAccepted: {
                var first = root.rows.find(r => !r.heading)
                if (first) Window.window.searchGo(first)
            }
        }
        Label {
            objectName: "searchHint"
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: Theme.text3
            font.pixelSize: Theme.fsSmall
            text: box.text.trim().length < 2
                  ? "Type a name: Fireball, Dagger, Grappled, Rest… Tap a result to go there; the magnifying glass shows it here."
                  : root.found === 0 ? "Nothing called that."
                  : root.found + " found"
        }
        ListView {
            id: list
            objectName: "searchResults"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: root.rows
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator {}
            delegate: Item {
                width: ListView.view.width
                height: modelData.heading ? 34 : rowLay.implicitHeight + 16

                Label {
                    visible: !!modelData.heading
                    text: modelData.heading || ""
                    color: Theme.gold2
                    font.pixelSize: Theme.fsSmall
                    font.bold: true
                    font.letterSpacing: 1
                    anchors { left: parent.left; leftMargin: 4; bottom: parent.bottom; bottomMargin: 6 }
                }

                Rectangle {
                    visible: !modelData.heading
                    anchors.fill: parent
                    color: rowTap.pressed ? Theme.surf3 : "transparent"
                    radius: 8
                }
                RowLayout {
                    id: rowLay
                    visible: !modelData.heading
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter
                              leftMargin: 4; rightMargin: 4 }
                    spacing: 10
                    Rectangle {
                        Layout.preferredWidth: 34
                        Layout.preferredHeight: 34
                        Layout.alignment: Qt.AlignTop
                        radius: 8
                        color: Theme.surf2
                        border.color: Theme.border
                        MIcon {
                            anchors.centerIn: parent
                            name: modelData.icon || "search"
                            size: 18
                            color: modelData.owned ? Theme.gold2 : Theme.text3
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Label {
                            objectName: "searchRow_" + (modelData.name || "")
                            text: modelData.name || ""
                            color: modelData.owned ? Theme.text : Theme.text2
                            font.pixelSize: Theme.fsBody
                            font.bold: true
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        Label {
                            visible: text.length > 0
                            text: modelData.sub || ""
                            color: Theme.text2
                            font.pixelSize: Theme.fsSmall
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        Label {
                            visible: text.length > 0
                            text: modelData.where || ""
                            color: Theme.indigo2
                            font.pixelSize: Theme.fsSmall
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }
                    // View -- a magnifying glass, as the browsers' rows have
                    ToolButton {
                        objectName: "searchDetails_" + (modelData.name || "")
                        visible: modelData.kind !== "page"
                        Layout.preferredWidth: 44
                        Layout.preferredHeight: 44
                        contentItem: Item {
                            MIcon { anchors.centerIn: parent; name: "search"; size: 20; color: Theme.text3 }
                        }
                        onClicked: root.showDetails(modelData)
                    }
                }
                Rectangle {
                    visible: !modelData.heading
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 1
                    color: Theme.border
                }
                MouseArea {
                    id: rowTap
                    objectName: "searchTap_" + (modelData.name || "")
                    enabled: !modelData.heading
                    anchors { fill: parent; rightMargin: modelData.kind !== "page" ? 52 : 0 }
                    onClicked: Window.window.searchGo(modelData)
                    onPressAndHold: root.showDetails(modelData)
                }
            }
        }
    }

    // ── one result's details ──────────────────────────────────────────
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        visible: root.shown !== null

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            MButton {
                objectName: "searchBack"
                primary: false
                implicitHeight: 36
                text: "Back"
                onClicked: root.shown = null
            }
            Label {
                objectName: "searchDetailTitle"
                text: root.info.name || ""
                color: Theme.gold2
                font.pixelSize: Theme.fsHead
                font.bold: true
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        Flickable {
            id: detailFlick
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: detailCol.implicitHeight + 12
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator {}
            ColumnLayout {
                id: detailCol
                width: detailFlick.width
                spacing: 8
                Label {
                    visible: text.length > 0
                    text: root.info.subtitle || ""
                    color: Theme.text2
                    font.pixelSize: Theme.fsBody
                    font.italic: true
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
                Repeater {
                    model: root.info.facts || []
                    Label {
                        text: modelData
                        color: Theme.text
                        font.pixelSize: Theme.fsSmall
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
                Rectangle {
                    visible: !!(root.info.desc || root.info.html)
                    Layout.fillWidth: true
                    height: 1
                    color: Theme.border
                }
                Label {
                    objectName: "searchDetailText"
                    visible: text.length > 0
                    text: root.info.html || root.info.desc || ""
                    textFormat: root.info.html ? Text.StyledText : Text.PlainText
                    color: Theme.text
                    font.pixelSize: Theme.fsBody
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }
        }
        MButton {
            objectName: "searchGoThere"
            Layout.fillWidth: true
            text: root.shown && root.shown.where ? "Go to " + root.shown.where.replace(/ › /g, ": ") : "Go there"
            visible: root.canGo
            onClicked: Window.window.searchGo(root.shown, true)
        }
    }
}
