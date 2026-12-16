"""The DM screen's map in 3D (desktop), in Qt Quick 3D.

Map3D shows what core/dm_mesh.py builds: the floor's ground, walls, doors,
blocks and shapes, stairs, spell areas, the party as stacks of checkers
with their portraits on top and the creatures as low-poly chess pieces.
The middle button turns the view, the right button moves it, the wheel
zooms, as on the 2D map; a click selects, and a piece can be dragged to
another square.

Where Qt Quick 3D can't run (no 3D graphics, or a build without it),
available() says so and the map stays 2D.

The chess pieces are based on "Low Poly Chess Set" by hanoldaa
(https://sketchfab.com/3d-models/low-poly-chess-set-0f440e2b01ca42f8b3fdee8178c51f20),
licensed under CC BY 4.0 (http://creativecommons.org/licenses/by/4.0/);
see data/models/CHESS_SET_CREDIT.txt.
"""
import json
import os
import re
import tempfile
from pathlib import Path

from PySide6.QtCore import Property, QByteArray, QObject, QSize, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter, QVector3D

from dnd_app.core import dm_map as M
from dnd_app.core import dm_mesh as D

MODELS = Path(__file__).resolve().parent.parent / "data" / "models"
CHESS_CREDIT = ('Chess pieces: "Low Poly Chess Set" by hanoldaa, CC BY 4.0 '
                "(sketchfab.com/3d-models/low-poly-chess-set-0f440e2b01ca42f8b3fdee8178c51f20)")

_why_not = None


def available():
    """True when the 3D view can be shown here; else False (see why_not())."""
    global _why_not
    if _why_not is not None:
        return _why_not == ""
    _why_not = ""
    if os.environ.get("MIMIC_NO_3D"):
        _why_not = "3D is turned off on this computer."
        return False
    try:
        from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
        from PySide6.QtQuick3D import QQuick3DGeometry  # noqa: F401
        from PySide6.QtQuickWidgets import QQuickWidget  # noqa: F401
    except ImportError:
        _why_not = "This copy of the app was built without 3D."
        return False
    api = QQuickWindow.graphicsApi()
    if api in (QSGRendererInterface.GraphicsApi.Software, QSGRendererInterface.GraphicsApi.OpenVG,
               QSGRendererInterface.GraphicsApi.Null):
        _why_not = "This computer's graphics can't show 3D."
        return False
    return True


def why_not():
    available()
    return _why_not


def failed(reason):
    """3D was tried and didn't work: the map stays 2D from now on."""
    global _why_not
    _why_not = reason


def darkvision_of(creature_name):
    from dnd_app.data.bestiary import get_creature
    c = get_creature(creature_name or "") or {}
    hit = re.search(r"darkvision\s+(\d+)", str(c.get("senses", "")), re.I)
    return int(hit.group(1)) if hit else 0


QML = r"""
import QtQuick
import QtQuick3D

Item {
    id: root
    focus: true
    property real yaw: -20
    property real pitch: -52
    property real dist: 30
    property vector3d target: Qt.vector3d(10, 0, 10)
    property int tick: 0
    property string dragging: ""
    property point last
    property point rdown
    function moved() { tick++; Qt.callLater(function() { tick++ }) }   // (again once the view has its new size)
    onYawChanged: moved(); onPitchChanged: moved(); onDistChanged: moved(); onTargetChanged: moved()
    onWidthChanged: moved(); onHeightChanged: moved()
    // the camera goes to a new view smoothly (now: at once, as when the view first opens)
    function aim(x, y, z, d, yw, pt, now) {
        glide.stop()
        yw = yaw + ((((yw - yaw) % 360) + 540) % 360) - 180      // (the short way round)
        if (now) { target = Qt.vector3d(x, y, z); dist = d; yaw = yw; pitch = pt; return }
        glide.toTarget = Qt.vector3d(x, y, z); glide.toDist = d; glide.toYaw = yw; glide.toPitch = pt
        glide.start()
    }
    ParallelAnimation {
        id: glide
        property vector3d toTarget
        property real toDist
        property real toYaw
        property real toPitch
        Vector3dAnimation { target: root; property: "target"; to: glide.toTarget; duration: 420; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "dist"; to: glide.toDist; duration: 420; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "yaw"; to: glide.toYaw; duration: 420; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "pitch"; to: glide.toPitch; duration: 420; easing.type: Easing.OutCubic }
    }
    function ground(mx, my, gy) {
        var a = view.mapTo3DScene(Qt.vector3d(mx, my, 0))
        var b = view.mapTo3DScene(Qt.vector3d(mx, my, 100))
        if (Math.abs(b.y - a.y) < 1e-6) return null
        var t = (gy - a.y) / (b.y - a.y)
        if (t < 0) return null
        return Qt.vector3d(a.x + (b.x - a.x) * t, gy, a.z + (b.z - a.z) * t)
    }

    View3D {
        id: view
        anchors.fill: parent
        camera: cam
        environment: SceneEnvironment {
            clearColor: mimic.back
            backgroundMode: SceneEnvironment.Color
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
        }
        Node {
            position: root.target
            eulerRotation: Qt.vector3d(root.pitch, root.yaw, 0)
            PerspectiveCamera { id: cam; z: root.dist; clipNear: 0.05; clipFar: 3000; fieldOfView: 40 }
        }
        // high over the camera's usual side, and a weaker fill from behind:
        // daylight, dusk or night, as the floor is lit and as whoever looks sees it
        DirectionalLight { eulerRotation: Qt.vector3d(-55, -30, 0); brightness: mimic.sun
                           color: mimic.sunColour; ambientColor: mimic.ambient
                           castsShadow: true; shadowFactor: 45; shadowMapQuality: Light.ShadowMapQualityVeryHigh
                           // (sized for this scene: a square is 1 unit, where Quick 3D expects 100)
                           shadowMapFar: root.dist * 3; shadowBias: 0.05; pcfFactor: 0.02
                           softShadowQuality: Light.PCF8 }
        DirectionalLight { eulerRotation: Qt.vector3d(-25, 150, 0); brightness: mimic.fill; color: "#e8ecf5" }
        // the light the torches, lanterns and spells give: bright out to their
        // bright light, fading through their dim light; the biggest cast shadows
        Repeater3D {
            model: mimic.glows
            delegate: PointLight {
                required property var modelData
                required property int index
                position: Qt.vector3d(modelData.x, modelData.y, modelData.z)
                color: modelData.colour
                brightness: mimic.glow
                // 1 / (1 + q d^2): half as bright at the edge of its bright light
                // (Quick 3D scales quadraticFade by 0.0001)
                quadraticFade: 10000 / (modelData.bright * modelData.bright)
                castsShadow: index < 6
                shadowFactor: 80; shadowMapQuality: Light.ShadowMapQualityHigh
                shadowMapFar: modelData.reach * 1.6 + 2; shadowBias: 0.02; pcfFactor: 0.02
                softShadowQuality: Light.PCF4
            }
        }

        // the table it all stands on: a pool of light under the map, fading into the dark
        Model {
            source: "#Rectangle"
            eulerRotation.x: -90
            position: Qt.vector3d(mimic.centre.x, mimic.groundY, mimic.centre.z)
            scale: Qt.vector3d(mimic.groundSize / 100, mimic.groundSize / 100, 1)
            castsShadows: false
            receivesShadows: false
            materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting
                                            baseColorMap: Texture { textureData: mimic.groundTex } }
        }

        Model { objectName: "solid"; pickable: true
                materials: PrincipledMaterial { vertexColorsEnabled: true; roughness: 0.95; metalness: 0
                                                cullMode: Material.NoCulling } }
        Model { objectName: "glass"; castsShadows: false
                materials: PrincipledMaterial { vertexColorsEnabled: true; roughness: 0.35; metalness: 0
                                                alphaMode: PrincipledMaterial.Blend; cullMode: Material.NoCulling
                                                depthDrawMode: Material.NeverDepthDraw } }
        Model {
            visible: mimic.pictureOn
            source: "#Rectangle"
            castsShadows: false
            eulerRotation.x: -90
            position: mimic.picturePos
            scale: mimic.pictureScale
            materials: PrincipledMaterial { roughness: 1; metalness: 0; specularAmount: 0
                                            baseColorMap: Texture { textureData: mimic.pictureTex } }
        }

        // the ready-made trees, rocks and camp things, each as its maker made it
        Repeater3D {
            model: mimic.decor
            delegate: Node {
                required property var modelData
                position: Qt.vector3d(modelData.x, 0, modelData.z)
                eulerRotation.y: modelData.yaw
                opacity: modelData.dim ? 0.3 : 1.0
                Model {
                    geometry: mimic.decorMesh(modelData.key)
                    scale: Qt.vector3d(modelData.scale, modelData.scale, modelData.scale)
                    materials: PrincipledMaterial { vertexColorsEnabled: true; roughness: 0.9; metalness: 0
                                                    cullMode: Material.NoCulling }
                }
            }
        }
        Repeater3D {
            model: mimic.pieces
            delegate: Node {
                id: pc
                required property var modelData
                property real s: modelData.scale
                position: Qt.vector3d(modelData.x, modelData.y, modelData.z)
                opacity: modelData.dim ? 0.3 : 1.0
                Model {
                    visible: pc.modelData.kind === "chess"
                    objectName: "piece:" + pc.modelData.id
                    pickable: true
                    geometry: pc.modelData.kind === "chess" ? mimic.chess(pc.modelData.piece) : null
                    scale: Qt.vector3d(pc.s * 1.05, pc.s * 1.05, pc.s * 1.05)
                    eulerRotation: Qt.vector3d(pc.modelData.down ? 90 : 0, 0, 0)
                    y: pc.modelData.down ? 0.4 * pc.s : 0
                    materials: PrincipledMaterial { baseColor: pc.modelData.colour; roughness: 0.45; metalness: 0.05 }
                }
                Repeater3D {
                    model: pc.modelData.kind === "checker" ? (pc.modelData.down ? 1 : 4) : 0
                    delegate: Model {
                        required property int index
                        source: "#Cylinder"
                        pickable: true
                        objectName: "piece:" + pc.modelData.id
                        position: Qt.vector3d(0, 0.115 + index * 0.25, 0)
                        scale: Qt.vector3d(pc.s * 0.0095, 0.0022, pc.s * 0.0095)
                        materials: PrincipledMaterial { baseColor: index % 2 ? Qt.darker(pc.modelData.colour, 1.15)
                                                                             : pc.modelData.colour
                                                        roughness: 0.5 }
                    }
                }
                Model {
                    visible: pc.modelData.kind === "checker"
                    source: "#Rectangle"
                    eulerRotation.x: -90
                    y: (pc.modelData.down ? 0.24 : 0.99) + 0.006
                    scale: Qt.vector3d(pc.s * 0.0082, pc.s * 0.0082, 1)
                    materials: PrincipledMaterial {
                        lighting: PrincipledMaterial.NoLighting
                        alphaMode: PrincipledMaterial.Mask
                        baseColorMap: Texture { textureData: pc.modelData.kind === "checker" ? mimic.portrait(pc.modelData.key) : null }
                    }
                }
                Model {
                    visible: pc.modelData.sel || pc.modelData.turn
                    source: "#Cylinder"
                    y: 0.012
                    scale: Qt.vector3d(pc.s * 0.0128, 0.0002, pc.s * 0.0128)
                    materials: PrincipledMaterial { baseColor: pc.modelData.sel ? "#22b8cf" : "#fcc419"
                                                    lighting: PrincipledMaterial.NoLighting }
                }
            }
        }
        Repeater3D {
            model: mimic.twinkles
            delegate: Node {
                required property var modelData
                position: Qt.vector3d(modelData.x, modelData.y, modelData.z)
                Model {
                    source: "#Sphere"
                    scale: Qt.vector3d(0.0016, 0.0042, 0.0016)
                    materials: PrincipledMaterial { baseColor: modelData.colour; lighting: PrincipledMaterial.NoLighting }
                    SequentialAnimation on opacity { loops: Animation.Infinite
                        NumberAnimation { from: 1; to: 0.25; duration: 700; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 0.25; to: 1; duration: 700; easing.type: Easing.InOutSine } }
                    NumberAnimation on eulerRotation.y { from: 0; to: 360; duration: 2400; loops: Animation.Infinite }
                }
                Model {
                    source: "#Sphere"
                    eulerRotation.z: 90
                    scale: Qt.vector3d(0.0016, 0.0042, 0.0016)
                    materials: PrincipledMaterial { baseColor: modelData.colour; lighting: PrincipledMaterial.NoLighting }
                }
            }
        }
        Repeater3D {
            model: mimic.lights
            delegate: Model {
                required property var modelData
                source: "#Sphere"
                position: Qt.vector3d(modelData.x, modelData.y, modelData.z)
                scale: Qt.vector3d(0.0024, 0.0024, 0.0024)
                materials: PrincipledMaterial { baseColor: modelData.colour; lighting: PrincipledMaterial.NoLighting }
            }
        }
    }

    // names over the pieces: laid out together, so none sits on another
    FontMetrics { id: fm; font.pixelSize: 12; font.bold: true }
    function labelText(d) { return d.name + (d.hp ? "  " + d.hp : "") }
    function rank(d) { return d.turn ? 0 : d.sel ? 1 : d.kind === "checker" ? 2 : 3 }
    property var spots: { root.tick; return placeLabels(mimic.labels ? mimic.pieces : []) }
    function placeLabels(ps) {
        var spots = [], order = []
        for (var i = 0; i < ps.length; i++) {
            var d = ps[i]
            var p = view.mapFrom3DScene(Qt.vector3d(d.x, d.y + d.top + 0.1, d.z))
            var w = fm.advanceWidth(labelText(d)) + 22, h = fm.height + 6
            var want = p.z > 0 && !d.dim && (rank(d) < 3 || root.dist < 16)
            spots.push({ show: false, ax: p.x, ay: p.y, x: p.x - w / 2, y: p.y - h - 3, w: w, h: h, depth: p.z })
            if (want) order.push(i)
        }
        order.sort(function(a, b) { var r = rank(ps[a]) - rank(ps[b]); return r ? r : spots[a].depth - spots[b].depth })
        var placed = []
        for (var k = 0; k < order.length; k++) {
            var s = spots[order[k]], clear = false
            for (var tries = 0; tries < 5 && !clear; tries++) {
                clear = true
                for (var j = 0; j < placed.length; j++) {
                    var o = placed[j]
                    if (s.x < o.x + o.w + 3 && o.x < s.x + s.w + 3 && s.y < o.y + o.h + 3 && o.y < s.y + s.h + 3) {
                        s.y = o.y - s.h - 3; clear = false; break
                    }
                }
            }
            s.show = clear || rank(ps[order[k]]) < 2
            if (s.show) placed.push(s)
        }
        return spots
    }
    Repeater {
        model: mimic.labels ? mimic.pieces : []
        delegate: Item {
            id: lab
            required property var modelData
            required property int index
            property var spot: root.spots[index] || ({ show: false, x: 0, y: 0, w: 0, h: 0, ax: 0, ay: 0 })
            visible: spot.show === true
            Rectangle {     // (a stalk down to its piece, when pushed up out of another's way)
                visible: lab.spot.ay - (lab.spot.y + lab.spot.h) > 6
                x: lab.spot.ax - 0.5; y: lab.spot.y + lab.spot.h
                width: 1; height: Math.max(0, lab.spot.ay - lab.spot.y - lab.spot.h)
                color: "#8090a0b0"
            }
            Rectangle {
                x: lab.spot.x; y: lab.spot.y; width: lab.spot.w; height: lab.spot.h
                radius: 5
                color: "#e60d1015"
                border.width: 1
                border.color: lab.modelData.turn ? "#fcc419" : (lab.modelData.sel ? "#22b8cf" : "#33ffffff")
                Rectangle {     // (whose side: the class colour, or the enemy's, or an ally's)
                    width: 6; height: 6; radius: 3
                    x: 7; anchors.verticalCenter: parent.verticalCenter
                    color: lab.modelData.kind === "checker" ? lab.modelData.colour : lab.modelData.rim
                }
                Text {
                    x: 17; anchors.verticalCenter: parent.verticalCenter
                    text: root.labelText(lab.modelData)
                    color: lab.modelData.down ? "#ff8787" : "#f1f3f5"
                    font: fm.font
                }
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        hoverEnabled: false
        onPressed: function(e) {
            glide.stop()
            root.last = Qt.point(e.x, e.y)
            root.forceActiveFocus()
            if (e.button === Qt.RightButton) root.rdown = Qt.point(e.x, e.y)
            if (e.button !== Qt.LeftButton) return
            var hit = view.pick(e.x, e.y)
            var name = hit.objectHit ? hit.objectHit.objectName : ""
            if (name.indexOf("piece:") === 0) {
                var id = name.substring(6)
                if (mimic.pressPiece(id, e.modifiers)) root.dragging = id
                return
            }
            var g = root.ground(e.x, e.y, mimic.floorY)
            mimic.click(g ? g.x : -1, g ? g.z : -1, e.modifiers)
        }
        onPositionChanged: function(e) {
            var dx = e.x - root.last.x, dy = e.y - root.last.y
            root.last = Qt.point(e.x, e.y)
            if (e.buttons & Qt.MiddleButton) {
                root.yaw -= dx * 0.4
                root.pitch = Math.max(-89, Math.min(-6, root.pitch - dy * 0.3))
            } else if (e.buttons & Qt.RightButton) {
                var k = root.dist * 0.0016
                var r = root.yaw * Math.PI / 180
                var rx = Math.cos(r), rz = -Math.sin(r)        // right, on the ground
                var fx = -Math.sin(r), fz = -Math.cos(r)       // ahead, on the ground
                root.target = Qt.vector3d(root.target.x - (rx * dx - fx * dy) * k, root.target.y,
                                          root.target.z - (rz * dx - fz * dy) * k)
            } else if ((e.buttons & Qt.LeftButton) && root.dragging !== "") {
                var g = root.ground(e.x, e.y, mimic.floorY)
                if (g) mimic.dragPiece(root.dragging, g.x, g.z)
            }
        }
        onReleased: function(e) {
            if (e.button === Qt.RightButton && Math.abs(e.x - root.rdown.x) + Math.abs(e.y - root.rdown.y) < 5) {
                // a right-click, not a pan: a piece's eyes (or back from them)
                var hit = view.pick(e.x, e.y)
                var name = hit.objectHit ? hit.objectHit.objectName : ""
                mimic.rightClick(name.indexOf("piece:") === 0 ? name.substring(6) : "")
                return
            }
            if (e.button === Qt.LeftButton && root.dragging !== "") {
                mimic.dropPiece(root.dragging)
                root.dragging = ""
            }
        }
        onWheel: function(w) {
            glide.stop()
            root.dist = Math.max(3, Math.min(400, root.dist * Math.pow(0.88, w.angleDelta.y / 120)))
        }
    }
}
"""


def _qml_file():
    """The scene's QML, written once to a file Qt Quick can load."""
    import hashlib
    path = Path(tempfile.gettempdir()) / f"mimic_map3d_{hashlib.sha1(QML.encode()).hexdigest()[:10]}.qml"
    if not path.exists() or path.read_text(encoding="utf-8") != QML:
        path.write_text(QML, encoding="utf-8")
    return path


class Bridge(QObject):
    """What the QML scene reads (the pieces, the textures) and calls back
    (clicks, drags) on the map it shows."""
    changed = Signal()

    def __init__(self, view):
        super().__init__(view)          # (it goes with the view)
        self.view = view
        self._pieces, self._twinkles, self._lights, self._glows = [], [], [], []
        self._decor, self._decor_mesh = [], {}
        self._sun, self._fill, self._glow = 0.85, 0.3, 0.45
        self._sun_colour, self._ambient = QColor("#ffffff"), QColor.fromRgbF(0.28, 0.29, 0.33)
        self._chess = {}
        self._portraits = {}
        self._pic = None
        self._pic_key = None
        self._pic_pos, self._pic_scale = QVector3D(), QVector3D(1, 1, 1)
        self._floor_y = 0.0
        self._ground_y = -0.31
        self._centre = QVector3D()
        self._labels = True
        self._back = QColor("#0d1015")
        self._ground_tex = None
        self._ground_size = 100.0

    # read by the scene
    def _get_pieces(self): return self._pieces
    def _get_twinkles(self): return self._twinkles
    def _get_lights(self): return self._lights
    def _get_glows(self): return self._glows
    def _get_decor(self): return self._decor
    def _get_sun(self): return self._sun
    def _get_fill(self): return self._fill
    def _get_glow(self): return self._glow
    def _get_sun_colour(self): return self._sun_colour
    def _get_ambient(self): return self._ambient
    def _get_pic_on(self): return self._pic is not None
    def _get_pic(self): return self._pic
    def _get_pic_pos(self): return self._pic_pos
    def _get_pic_scale(self): return self._pic_scale
    def _get_floor_y(self): return self._floor_y
    def _get_labels(self): return self._labels
    def _get_back(self): return self._back
    def _get_ground_tex(self): return self._ground_tex
    def _get_ground_size(self): return self._ground_size
    def _get_ground_y(self): return self._ground_y
    def _get_centre(self): return self._centre

    pieces = Property("QVariantList", _get_pieces, notify=changed)
    twinkles = Property("QVariantList", _get_twinkles, notify=changed)
    lights = Property("QVariantList", _get_lights, notify=changed)
    glows = Property("QVariantList", _get_glows, notify=changed)
    decor = Property("QVariantList", _get_decor, notify=changed)
    sun = Property(float, _get_sun, notify=changed)
    fill = Property(float, _get_fill, notify=changed)
    glow = Property(float, _get_glow, notify=changed)
    sunColour = Property(QColor, _get_sun_colour, notify=changed)
    ambient = Property(QColor, _get_ambient, notify=changed)
    pictureOn = Property(bool, _get_pic_on, notify=changed)
    pictureTex = Property(QObject, _get_pic, notify=changed)
    picturePos = Property(QVector3D, _get_pic_pos, notify=changed)
    pictureScale = Property(QVector3D, _get_pic_scale, notify=changed)
    floorY = Property(float, _get_floor_y, notify=changed)
    labels = Property(bool, _get_labels, notify=changed)
    back = Property(QColor, _get_back, notify=changed)
    groundTex = Property(QObject, _get_ground_tex, notify=changed)
    groundSize = Property(float, _get_ground_size, notify=changed)
    groundY = Property(float, _get_ground_y, notify=changed)
    centre = Property(QVector3D, _get_centre, notify=changed)

    @Slot(str, result=QObject)
    def chess(self, name):
        if name not in self._chess:
            self._chess[name] = _keep(_chess_geometry(name if name in M_GLYPHS else "pawn"), self.view.anchor)
        return self._chess[name]

    @Slot(str, result=QObject)
    def decorMesh(self, key):
        """A ready-made model's shape (made once, then shared)."""
        if key not in self._decor_mesh:
            from dnd_app.core import dm_decor
            floats = dm_decor.mesh(key)
            if not len(floats):
                return None
            self._decor_mesh[key] = _keep(_mesh_geometry(floats), self.view.anchor)
        return self._decor_mesh[key]

    @Slot(str, result=QObject)
    def portrait(self, key):
        hit = self._portraits.get(key)
        if hit is None:
            hit = _keep(_texture(self.view.portrait_image(key)), self.view.anchor)
            self._portraits[key] = hit
        return hit

    def forget_portraits(self):
        self._portraits = {}

    # called by the scene
    @Slot(float, float, int)
    def click(self, x, z, mods):
        self.view.clicked(x, z, Qt.KeyboardModifier(mods))

    @Slot(str, int, result=bool)
    def pressPiece(self, pid, mods):
        return self.view.press_piece(pid, Qt.KeyboardModifier(mods))

    @Slot(str, float, float)
    def dragPiece(self, pid, x, z):
        self.view.drag_piece(pid, x, z)

    @Slot(str)
    def dropPiece(self, pid):
        self.view.drop_piece(pid)

    @Slot(str)
    def rightClick(self, pid):
        fn = getattr(self.view.owner, "right_click_3d", None)
        if fn:
            fn(pid)


def _keep(obj, anchor=None):
    """Kept for good: not freed by the scene, nor with the first piece that
    used it (Qt Quick 3D gives a shape or a picture to the first model it's
    put on, unless something else already has it)."""
    from PySide6.QtQml import QQmlEngine
    QQmlEngine.setObjectOwnership(obj, QQmlEngine.ObjectOwnership.CppOwnership)
    if anchor is not None:
        obj.setParentItem(anchor)
    return obj


M_GLYPHS = ("pawn", "knight", "bishop", "rook", "queen", "king")
_CHESS = None
_HEIGHTS = {}


def _chess_data():
    global _CHESS
    if _CHESS is None:
        _CHESS = (json.loads((MODELS / "chess_pieces.json").read_text()), (MODELS / "chess_pieces.bin").read_bytes())
    return _CHESS


def chess_height(name):
    """How tall a chess piece stands, at scale 1 (its base at 0)."""
    if name not in _HEIGHTS:
        import struct
        index, data = _chess_data()
        off, n = index.get(name, index["pawn"])
        vals = struct.unpack_from(f"<{n * 6}f", data, off)
        _HEIGHTS[name] = max(vals[1::6])
    return _HEIGHTS[name]


def _piece_top(p):
    """Where a piece's name goes, above its base."""
    s = p.get("scale", 1.0)
    if p.get("kind") == "checker":
        return 0.3 if p.get("down") else 1.0
    return 0.45 * s if p.get("down") else chess_height(p.get("piece", "pawn")) * s * 1.05


def _ground_image(back, size=256):
    """The table under the map: a soft pool of light, lighter in the middle,
    the background's own colour at its edge (so it has no edge to see)."""
    from PySide6.QtGui import QPainter, QRadialGradient
    k = 0.07
    mid = QColor.fromRgbF(back.redF() + (0.55 - back.redF()) * k, back.greenF() + (0.58 - back.greenF()) * k,
                          back.blueF() + (0.64 - back.blueF()) * k)
    img = QImage(size, size, QImage.Format_RGB32)
    img.fill(back)
    g = QRadialGradient(size / 2, size / 2, size / 2)
    for at in range(11):                    # (eased, so there's no ring where it ends)
        t = at / 10
        f = (1 - t) ** 2 * (1 + 2 * t)
        g.setColorAt(t, QColor.fromRgbF(back.redF() + (mid.redF() - back.redF()) * f,
                                        back.greenF() + (mid.greenF() - back.greenF()) * f,
                                        back.blueF() + (mid.blueF() - back.blueF()) * f))
    p = QPainter(img)
    p.fillRect(img.rect(), g)
    p.end()
    return img


def _chess_geometry(name):
    from PySide6.QtQuick3D import QQuick3DGeometry
    index, data = _chess_data()
    off, n = index[name]
    raw = data[off:off + n * 24]
    g = QQuick3DGeometry()
    g.setVertexData(QByteArray(raw))
    g.setStride(24)
    g.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
    A = QQuick3DGeometry.Attribute
    g.addAttribute(A.PositionSemantic, 0, A.F32Type)
    g.addAttribute(A.NormalSemantic, 12, A.F32Type)
    import struct
    vals = struct.unpack_from(f"<{n * 6}f", raw)
    xs, ys, zs = vals[0::6], vals[1::6], vals[2::6]
    g.setBounds(QVector3D(min(xs), min(ys), min(zs)), QVector3D(max(xs), max(ys), max(zs)))
    g.update()
    return g


def _mesh_geometry(floats):
    from PySide6.QtQuick3D import QQuick3DGeometry
    g = QQuick3DGeometry()
    _fill(g, floats)
    return g


def _fill(g, floats):
    from PySide6.QtQuick3D import QQuick3DGeometry
    g.clear()
    A = QQuick3DGeometry.Attribute
    g.setStride(40)
    g.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
    g.addAttribute(A.PositionSemantic, 0, A.F32Type)
    g.addAttribute(A.NormalSemantic, 12, A.F32Type)
    g.addAttribute(A.ColorSemantic, 24, A.F32Type)
    g.setVertexData(QByteArray(floats.tobytes()))
    lo, hi = D.bounds(floats)
    g.setBounds(QVector3D(*lo), QVector3D(*hi))
    g.update()


def _texture(img):
    from PySide6.QtQuick3D import QQuick3DTextureData
    # (a texture's rows run bottom to top)
    img = img.convertToFormat(QImage.Format_RGBA8888).mirrored(False, True)
    t = QQuick3DTextureData()
    t.setSize(QSize(img.width(), img.height()))
    t.setFormat(QQuick3DTextureData.Format.RGBA8)
    t.setHasTransparency(True)
    t.setTextureData(QByteArray(bytes(img.constBits())[:img.sizeInBytes()]))
    return t


def make_view(owner, parent=None):
    """The 3D view (a QQuickWidget) for a map, or None where 3D can't run.
    owner gives what it shows and takes the clicks:
      owner.scene_3d() -> dm_mesh.build()'s dict, or None
      owner.portrait_image(key) -> a QImage of a character's portrait
      owner.clicked_3d(x, y, mods), owner.press_piece_3d(id, mods) -> bool,
      owner.drag_piece_3d(id, x, y), owner.drop_piece_3d(id), owner.key_3d(event) -> bool
    (all but the first two optional: without them the view only looks)."""
    if not available():
        return None
    global _CLS
    try:
        if _CLS is None:
            _CLS = _widget_class()
        return _CLS(owner, parent)
    except Exception as ex:            # a graphics driver's own trouble
        failed(f"3D didn't start here: {ex}")
        return None


_CLS = None


def _widget_class():
    from PySide6.QtQuickWidgets import QQuickWidget

    class W(QQuickWidget):
        def __init__(self, owner, parent=None):
            super().__init__(parent)
            self.owner = owner
            self.bridge = Bridge(self)
            self.rootContext().setContextProperty("mimic", self.bridge)
            self.setResizeMode(QQuickWidget.SizeRootObjectToView)
            self.setSource(QUrl.fromLocalFile(str(_qml_file())))
            if self.status() != QQuickWidget.Status.Ready:
                raise RuntimeError("; ".join(e.toString() for e in self.errors()) or "the scene didn't load")
            from PySide6.QtQuick3D import QQuick3DObject
            root = self.rootObject()
            self._solid_model = root.findChild(QQuick3DObject, "solid")
            self._glass_model = root.findChild(QQuick3DObject, "glass")
            self.anchor = self._solid_model
            self._solid = self._glass = None
            self._aimed_at = None
            self._pending = QTimer(self); self._pending.setSingleShot(True); self._pending.setInterval(30)
            self._pending.timeout.connect(self.rebuild)
            self.setFocusPolicy(Qt.StrongFocus)
            self.sceneGraphError.connect(self._graphics_error)

        def _graphics_error(self, _error, message):
            """The graphics driver gave up after all: back to 2D, for good."""
            self._give_up(f"3D stopped working on this computer ({message}).")

        def _give_up(self, reason):
            failed(reason)
            lost = getattr(self.owner, "lost_3d", None)
            if lost is not None:
                QTimer.singleShot(0, lost)

        # what the owner calls
        def refresh(self):
            """The map changed: draw it again (soon, once)."""
            if self.isVisible():
                self._pending.start()

        def set_back(self, colour):
            self.bridge._back = QColor(colour)
            self.bridge._ground_tex = _keep(_texture(_ground_image(self.bridge._back)), self.anchor)

        def set_labels(self, on):
            self.bridge._labels = bool(on)
            self.bridge.changed.emit()

        def rebuild(self):
            sc = self.owner.scene_3d()
            if sc is None:
                return
            if self._solid is None:
                self._solid, self._glass = _keep(_mesh_geometry(sc["solid"]), self.anchor), _keep(_mesh_geometry(sc["glass"]), self.anchor)
                self._solid_model.setProperty("geometry", self._solid)
                self._glass_model.setProperty("geometry", self._glass)
            else:
                _fill(self._solid, sc["solid"])
                _fill(self._glass, sc["glass"])
            fy = sc.get("floor_y", 0.0)
            b = self.bridge
            b._floor_y = 0.0
            b._pieces = [dict(p, top=_piece_top(p)) for p in sc["pieces"]]
            b._ground_y = sc.get("ground_y", -0.31)
            b._centre = QVector3D(*sc["centre"])
            b._ground_size = max(40.0, sc["extent"] * 3.2)
            if b._ground_tex is None:
                b._ground_tex = _keep(_texture(_ground_image(b._back)), self.anchor)
            b._twinkles = sc["twinkles"]
            b._lights = sc["lights"]
            b._glows = sc.get("glows", [])
            b._decor = sc.get("decor", [])
            md = sc.get("mood") or D.mood("bright")
            b._sun, b._fill, b._glow = md["sun"], md["fill"], md["glow"]
            b._sun_colour, b._ambient = QColor(md["sun_colour"]), QColor.fromRgbF(*md["ambient"])
            pic = sc.get("picture_image")
            if pic is not None:
                key = sc.get("picture_key")
                if key != b._pic_key:
                    b._pic, b._pic_key = _keep(_texture(pic), self.anchor), key
                x, z, w, h = sc["picture_rect"]
                b._pic_pos = QVector3D(x + w / 2, -0.02, z + h / 2)
                b._pic_scale = QVector3D(w / 100, h / 100, 1)
            else:
                b._pic, b._pic_key = None, None
            b.changed.emit()
            aim = (sc.get("map_id"), round(fy, 3))
            if aim != self._aimed_at:
                self._aimed_at = aim
                self.fit(sc)

        def fit(self, sc=None):
            sc = sc or self.owner.scene_3d()
            if sc is None:
                return
            cx, _cy, cz = sc["centre"]
            ext = max(6.0, sc["extent"])
            first = not getattr(self, "_framed", False)
            self._framed = True
            self.rootObject().aim(cx, 0.0, cz, ext * 1.4, -20.0, -52.0, first)

        def glide(self, x, z, dist=None, yaw=None, pitch=None):
            """Move the camera smoothly to look at (x, z); what's left out stays."""
            r = self.rootObject()
            r.aim(x, 0.0, z, r.property("dist") if dist is None else dist,
                  r.property("yaw") if yaw is None else yaw, r.property("pitch") if pitch is None else pitch, False)

        def portrait_image(self, key):
            return self.owner.portrait_image(key)

        def turn(self, degrees):
            r = self.rootObject()
            r.setProperty("yaw", r.property("yaw") + degrees)

        # what the scene calls
        def clicked(self, x, z, mods):
            fn = getattr(self.owner, "clicked_3d", None)
            if fn:
                fn(x, z, mods)

        def press_piece(self, pid, mods):
            fn = getattr(self.owner, "press_piece_3d", None)
            return bool(fn and fn(pid, mods))

        def drag_piece(self, pid, x, z):
            fn = getattr(self.owner, "drag_piece_3d", None)
            if fn:
                fn(pid, x, z)

        def drop_piece(self, pid):
            fn = getattr(self.owner, "drop_piece_3d", None)
            if fn:
                fn(pid)

        def keyPressEvent(self, e):
            fn = getattr(self.owner, "key_3d", None)
            if fn is None or not fn(e):
                super().keyPressEvent(e)

        def showEvent(self, e):
            super().showEvent(e)
            self._pending.start()
            if not getattr(self, "_api_checked", False):
                self._api_checked = True
                QTimer.singleShot(300, self._check_api)

        def _check_api(self):
            """Qt Quick can end up drawing without a 3D graphics API (no
            suitable driver): then nothing 3D shows, so it counts as failing."""
            from PySide6.QtQuick import QSGRendererInterface
            ri = self.quickWindow().rendererInterface()
            if ri is not None and not QSGRendererInterface.isApiRhiBased(ri.graphicsApi()):
                self._give_up("This computer's graphics can't show 3D.")

    return W


def portrait_disc(char, picture, size=192):
    """A character's portrait cut to a circle, for the top of their checker."""
    from PySide6.QtCore import QRectF
    from dnd_app.ui_desktop.portrait import _paint
    img = QImage(size, size, QImage.Format_RGBA8888_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    _paint(p, QRectF(2, 2, size - 4, size - 4), char, picture)
    p.end()
    return img.convertToFormat(QImage.Format_RGBA8888)
