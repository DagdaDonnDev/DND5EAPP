import QtQuick
import QtQuick.Controls

// A character's round portrait (core/portrait.py decides what it shows):
// their picture, cut to a circle in Python and ringed in gold; else their
// class's emblem on a disc tinted with the class colour; else their
// initials. `info` is a bridge's {picture, emblem, colour, initials}.
// The disc's colours are worked out as desktop's (portrait.disc_colours):
// the ring falls back to the theme's border where the class colour would
// vanish, and the emblem is the class colour where it stands out on the
// disc, else white or the page colour, whichever reads better.
Item {
    id: root
    property var info: ({})
    property real size: 48

    implicitWidth: size
    implicitHeight: size
    width: size
    height: size

    readonly property string picture: info && info.picture ? info.picture : ""
    readonly property string emblem: info && info.emblem ? info.emblem : ""
    readonly property color classColour: info && info.colour ? info.colour : "#8f8da8"
    readonly property real ringWidth: Math.max(1.5, size / 25)
    readonly property color fill: Qt.tint(Theme.surf, Qt.rgba(classColour.r, classColour.g, classColour.b, 0.30))
    readonly property color ring: Theme.contrast(classColour, Theme.surf) < 1.6 ? Theme.border2 : classColour
    readonly property color ink: Theme.contrast(classColour, fill) >= 3 ? classColour
                                 : (Theme.contrast("#ffffff", fill) >= Theme.contrast(Theme.bg, fill) ? "#ffffff" : Theme.bg)

    Rectangle {
        anchors.fill: parent
        visible: root.picture === ""
        radius: width / 2
        color: root.fill
        border.color: root.ring
        border.width: root.ringWidth
    }
    MIcon {
        anchors.centerIn: parent
        visible: root.picture === "" && root.emblem !== ""
        name: root.emblem
        size: root.size * 0.56
        color: root.ink
    }
    Label {
        anchors.centerIn: parent
        visible: root.picture === "" && root.emblem === ""
        text: root.info && root.info.initials ? root.info.initials : "?"
        color: root.ink
        font.pixelSize: Math.max(9, Math.round(root.size * 0.36))
        font.bold: true
    }
    Image {
        anchors.fill: parent
        anchors.margins: root.ringWidth / 2
        visible: root.picture !== ""
        source: root.picture
        smooth: true
        mipmap: true
        fillMode: Image.PreserveAspectFit
    }
    Rectangle {
        anchors.fill: parent
        visible: root.picture !== ""
        radius: width / 2
        color: "transparent"
        border.color: Theme.gold
        border.width: root.ringWidth
    }
}
