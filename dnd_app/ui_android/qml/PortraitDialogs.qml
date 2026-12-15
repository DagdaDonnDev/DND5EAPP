import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import Mimic

// The portrait's menu and its Move or zoom, the same as desktop's
// (ui_desktop/portrait.py): tap the portrait at the top of a sheet page
// (SheetHeader.qml) for Choose picture..., Move or zoom... and Use the
// <class> emblem. App.qml holds one of these; openMenu() opens it.
Item {
    id: root
    readonly property QtObject sheetBridge: Window.window ? Window.window.sheetBridge : null

    function openMenu() {
        var opts = [{key: "choose", text: "Choose picture…", icon: "file"}]
        if (sheetBridge.hasPortraitPicture) {
            opts.push({key: "move", text: "Move or zoom…", icon: "search"})
            opts.push({key: "emblem", icon: "undo",
                       text: sheetBridge.portraitClass.length > 0
                             ? "Use the " + sheetBridge.portraitClass + " emblem" : "Remove picture"})
        }
        menu.options = opts
        menu.open()
    }

    MOptionsDialog {
        id: menu
        objectName: "portraitMenu"
        heading: "Your picture"
        onPicked: (key) => {
            if (key === "choose")
                fileDialog.open()
            else if (key === "move")
                crop.open()
            else if (key === "emblem")
                root.sheetBridge.clearPortrait()
        }
    }

    FileDialog {
        id: fileDialog
        title: "Choose a picture"
        nameFilters: ["Pictures (*.png *.jpg *.jpeg *.webp *.bmp *.gif)", "All files (*)"]
        fileMode: FileDialog.OpenFile
        // straight on to placing it; Cancel there keeps it centred
        onAccepted: if (root.sheetBridge.setPortraitFromUrl(selectedFile.toString())) crop.open()
    }

    // Move or zoom: the whole picture with the circle that shows over it.
    // Drag to move, pinch or the slider to zoom. Where the circle may go is
    // worked out as core/portrait.circle_rect does.
    Dialog {
        id: crop
        objectName: "portraitCrop"
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(parent ? parent.width - 32 : 340, 340)
        padding: 16
        background: Rectangle { color: Theme.surf; radius: 12; border.color: Theme.border2 }
        Overlay.modal: Rectangle { color: Theme.scrim }

        readonly property real boxSize: 260
        readonly property real circle: 236
        readonly property real maxZoom: 4
        property real cx: 0.5
        property real cy: 0.5
        property real zoom: 1

        function rectFor(w, h) {
            if (w <= 0 || h <= 0)
                return [0, 0, 1]
            var side = Math.min(w, h) / Math.max(1, zoom)
            var left = Math.min(Math.max(cx * w - side / 2, 0), w - side)
            var top = Math.min(Math.max(cy * h - side / 2, 0), h - side)
            return [left, top, side]
        }
        function settle() {
            var w = pic.implicitWidth, h = pic.implicitHeight
            if (w <= 0 || h <= 0)
                return
            var r = rectFor(w, h)
            cx = (r[0] + r[2] / 2) / w
            cy = (r[1] + r[2] / 2) / h
        }
        function setZoom(z) {
            zoom = Math.max(1, Math.min(maxZoom, z))
            settle()
        }

        onAboutToShow: {
            var c = root.sheetBridge.portraitCrop
            cx = c[0]; cy = c[1]; zoom = c[2]
            settle()
        }

        contentItem: ColumnLayout {
            spacing: 10
            Label {
                text: "Move or zoom"
                color: Theme.gold2
                font.pixelSize: Theme.fsHead
                font.bold: true
            }
            Label {
                text: "Drag the picture to move it. The circle is what shows."
                color: Theme.text2
                font.pixelSize: Theme.fsSmall
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            Item {
                id: box
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: crop.boxSize
                Layout.preferredHeight: crop.boxSize
                clip: true
                Rectangle { anchors.fill: parent; color: Theme.bg; radius: 8 }
                Image {
                    id: pic
                    objectName: "portraitCropPicture"
                    source: crop.visible ? root.sheetBridge.portraitFullPicture : ""
                    smooth: true
                    mipmap: true
                    onStatusChanged: if (status === Image.Ready) crop.settle()
                    readonly property var r: crop.rectFor(implicitWidth, implicitHeight)
                    readonly property real s: crop.circle / r[2]
                    readonly property real off: (crop.boxSize - crop.circle) / 2
                    x: off - r[0] * s
                    y: off - r[1] * s
                    width: implicitWidth * s
                    height: implicitHeight * s
                }
                // what's outside the circle, dimmed; the circle, dashed gold
                Canvas {
                    anchors.fill: parent
                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.reset()
                        var off = (crop.boxSize - crop.circle) / 2, r = crop.circle / 2
                        ctx.fillStyle = Qt.rgba(0, 0, 0, 0.6)
                        ctx.fillRect(0, 0, width, height)
                        ctx.globalCompositeOperation = "destination-out"
                        ctx.beginPath()
                        ctx.arc(off + r, off + r, r, 0, 2 * Math.PI)
                        ctx.fill()
                        ctx.globalCompositeOperation = "source-over"
                        ctx.strokeStyle = Theme.gold2
                        ctx.lineWidth = 2
                        ctx.setLineDash([6, 4])
                        ctx.beginPath()
                        ctx.arc(off + r, off + r, r, 0, 2 * Math.PI)
                        ctx.stroke()
                    }
                }
                DragHandler {
                    target: null
                    property point last
                    onActiveChanged: last = centroid.position
                    onCentroidChanged: {
                        if (!active || pic.implicitWidth <= 0)
                            return
                        var p = centroid.position
                        crop.cx -= (p.x - last.x) / pic.s / pic.implicitWidth
                        crop.cy -= (p.y - last.y) / pic.s / pic.implicitHeight
                        last = p
                        crop.settle()
                    }
                }
                PinchHandler {
                    target: null
                    property real startZoom: 1
                    onActiveChanged: if (active) startZoom = crop.zoom
                    onActiveScaleChanged: if (active) crop.setZoom(startZoom * activeScale)
                }
            }
            RowLayout {
                spacing: 10
                MIcon { name: "search"; size: 16; color: Theme.text3 }
                Slider {
                    objectName: "portraitZoom"
                    Layout.fillWidth: true
                    from: 1
                    to: crop.maxZoom
                    value: crop.zoom
                    onMoved: crop.setZoom(value)
                }
            }
            RowLayout {
                spacing: 10
                MButton {
                    Layout.fillWidth: true
                    primary: false
                    text: "Cancel"
                    onClicked: crop.close()
                }
                MButton {
                    objectName: "portraitUse"
                    Layout.fillWidth: true
                    text: "Use this picture"
                    onClicked: {
                        root.sheetBridge.setPortraitCrop(crop.cx, crop.cy, crop.zoom)
                        crop.close()
                    }
                }
            }
        }
    }
}
