"""The round portrait on the desktop: the sheet header's (click it to
choose a picture, move or zoom it, or go back to the class emblem) and
each start-screen row's. What it shows is core/portrait.py's to decide."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFileDialog, QMenu, QSlider, QWidget, QHBoxLayout

import dnd_app.ui_desktop.style.theme as T
from dnd_app.core import portrait as P
from dnd_app.ui_desktop import icons as _icons

PICTURE_FILTER = "Pictures (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"


def _paint(p: QPainter, rect: QRectF, char: dict, circle=None):
    """Draw char's portrait into rect: their picture (already cut to a
    circle: `circle`), else their class emblem on its disc, else their
    initials."""
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    ring_w = max(1.5, rect.width() / 25)
    inner = rect.adjusted(ring_w / 2, ring_w / 2, -ring_w / 2, -ring_w / 2)
    if circle is not None:
        p.drawPixmap(inner, circle, QRectF(circle.rect()))
        p.setPen(QPen(QColor(T.GOLD), ring_w)); p.setBrush(Qt.NoBrush)
        p.drawEllipse(inner)
        return
    cls = P.first_class(char)
    fill, ring, ink = P.disc_colours(cls, T.SURF, T.BG, T.BORDER2)
    p.setPen(QPen(QColor(ring), ring_w)); p.setBrush(QColor(fill))
    p.drawEllipse(inner)
    name = P.emblem(char)
    path = _icons._FILLS.get(name) if name else None
    if path is not None:
        side = rect.width() * P.EMBLEM_SCALE
        p.save()
        p.translate(rect.center().x() - side / 2, rect.center().y() - side / 2)
        p.scale(side / 24.0, side / 24.0)
        p.setPen(Qt.NoPen); p.setBrush(QColor(ink))
        p.drawPath(path)
        p.restore()
    else:
        f = QFont(p.font()); f.setBold(True); f.setPixelSize(max(9, round(rect.height() * 0.36)))
        p.setFont(f); p.setPen(QColor(ink))
        p.drawText(rect, Qt.AlignCenter, P.initials(char.get("name", "")))


class PortraitView(QWidget):
    """A character's round portrait, `size` across. With editable=True
    (the sheet header) a click opens its menu, and `changed` fires once
    the character's picture has changed."""
    changed = Signal()

    def __init__(self, char: dict, size: int = 50, editable: bool = False, parent=None):
        super().__init__(parent)
        self._char = char
        self._size = size
        self._editable = editable
        self._cache = None          # (key, pixmap): the picture cut to a circle
        self._hover = False
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground)
        if editable:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Your character's picture: click to choose one, move it, or go back to "
                            "your class's emblem")
            self.setAccessibleName("Character picture")

    def set_character(self, char: dict):
        self._char = char
        self._cache = None
        self.update()

    def refresh(self):
        self._cache = None
        self.update()

    def _circle(self):
        if not P.has_picture(self._char):
            return None
        dpr = self.devicePixelRatioF()
        px = round(self._size * dpr)
        por = self._char.get("portrait") or {}
        key = (len(por.get("image", "")), por.get("image", "")[:64], P.crop(self._char), px)
        if self._cache is None or self._cache[0] != key:
            img = P.circle_image(self._char, px)
            pm = QPixmap.fromImage(img) if img is not None else None
            self._cache = (key, pm)
        return self._cache[1]

    def paintEvent(self, _e):
        p = QPainter(self)
        r = QRectF(0, 0, self._size, self._size)
        _paint(p, r, self._char, self._circle())
        if self._editable and self._hover:
            # a pencil badge, bottom right: this can be changed
            b = self._size * 0.40
            br = QRectF(self._size - b, self._size - b, b, b)
            p.setPen(QPen(QColor(T.BORDER2), 1)); p.setBrush(QColor(T.SURF3))
            p.drawEllipse(br.adjusted(0.5, 0.5, -0.5, -0.5))
            pm = _icons.pixmap("pencil", round(b * 0.62), T.TEXT)
            p.drawPixmap(QPointF(br.center().x() - b * 0.31, br.center().y() - b * 0.31), pm)
        p.end()

    def enterEvent(self, e):
        self._hover = True; self.update(); super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False; self.update(); super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._editable and e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.open_menu()
        else:
            super().mouseReleaseEvent(e)

    # ── the menu ──
    def open_menu(self, at=None):
        m = QMenu(self)
        a = m.addAction(_icons.icon("file"), "Choose picture…")
        a.triggered.connect(self.choose_picture)
        if P.has_picture(self._char):
            a = m.addAction(_icons.icon("search"), "Move or zoom…")
            a.triggered.connect(self.move_or_zoom)
            m.addSeparator()
            cls = P.first_class(self._char)
            a = m.addAction(_icons.icon("undo"), f"Use the {cls} emblem" if P.emblem(self._char)
                            else "Remove picture")
            a.triggered.connect(self.use_class_picture)
        m.popup(at or self.mapToGlobal(self.rect().bottomLeft()))
        return m

    def choose_picture(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a picture", "", PICTURE_FILTER)
        if not path:
            return
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError as e:
            from dnd_app.ui_desktop.popups import Tell
            Tell.warning(self, "Picture", f"Couldn't open that file: {e}")
            return
        new = P.picture_from_bytes(data)
        if new is None:
            from dnd_app.ui_desktop.popups import Tell
            Tell.warning(self, "Picture", "That file isn't a picture MIMIC can read. Try a PNG or JPEG.")
            return
        self._char["portrait"] = new
        # straight on to placing it; Cancel there keeps it centred
        move_or_zoom(self, self._char)
        self.refresh(); self.changed.emit()

    def move_or_zoom(self):
        if move_or_zoom(self, self._char) is not None:
            self.refresh(); self.changed.emit()

    def use_class_picture(self):
        P.clear_picture(self._char)
        self.refresh(); self.changed.emit()


# ── Move or zoom ─────────────────────────────────────────────────────────
class _CropView(QWidget):
    """The picture with the circle that shows over it: drag to move it,
    the wheel (or the slider below) to zoom."""
    moved = Signal()
    BOX, CIRCLE = 260, 236

    def __init__(self, image, x, y, zoom):
        super().__init__()
        self.img = QPixmap.fromImage(image)
        self.w, self.h = image.width(), image.height()
        self.x, self.y, self.zoom = x, y, zoom
        self._drag = None
        self.setFixedSize(self.BOX, self.BOX)
        self.setCursor(Qt.OpenHandCursor)
        self.setAccessibleName("Picture: drag to move it")

    def set_zoom(self, z):
        self.zoom = max(1.0, min(P.MAX_ZOOM, z))
        self._settle(); self.update(); self.moved.emit()

    def _settle(self):
        """Keep the circle on the picture: x, y become its real centre."""
        left, top, side = P.circle_rect(self.w, self.h, self.x, self.y, self.zoom)
        self.x, self.y = (left + side / 2) / self.w, (top + side / 2) / self.h

    def _scale(self):
        side = P.circle_rect(self.w, self.h, self.x, self.y, self.zoom)[2]
        return self.CIRCLE / side

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath(); clip.addRoundedRect(QRectF(self.rect()), 8, 8)
        p.setClipPath(clip)
        p.fillRect(self.rect(), QColor(T.BG))
        left, top, side = P.circle_rect(self.w, self.h, self.x, self.y, self.zoom)
        s = self._scale()
        off = (self.BOX - self.CIRCLE) / 2
        p.drawPixmap(QRectF(off - left * s, off - top * s, self.w * s, self.h * s), self.img, QRectF(self.img.rect()))
        # dim what's outside the circle
        outside = QPainterPath(); outside.addRect(QRectF(self.rect()))
        hole = QPainterPath(); hole.addEllipse(QRectF(off, off, self.CIRCLE, self.CIRCLE))
        p.fillPath(outside.subtracted(hole), QColor(0, 0, 0, 150))
        pen = QPen(QColor(T.GOLD2), 2, Qt.DashLine)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(off, off, self.CIRCLE, self.CIRCLE))
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.position()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        d = e.position() - self._drag
        self._drag = e.position()
        s = self._scale()
        self.x -= d.x() / s / self.w
        self.y -= d.y() / s / self.h
        self._settle(); self.update(); self.moved.emit()

    def mouseReleaseEvent(self, _e):
        self._drag = None
        self.setCursor(Qt.OpenHandCursor)

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120
        self.set_zoom(self.zoom * (1.1 ** steps))


def move_or_zoom(parent, char: dict):
    """The Move or zoom pop-up for char's picture. Returns (x, y, zoom)
    once Use this picture is pressed (char is updated), else None."""
    from dnd_app.ui_desktop.popups import Popup
    img = P.picture(char)
    if img is None:
        return None
    x, y, zoom = P.crop(char)
    pop = Popup(parent, "Move or zoom", "Drag the picture to move it. The circle is what shows.")
    view = _CropView(img, x, y, zoom)
    view._settle()
    row = QHBoxLayout(); row.addStretch(1); row.addWidget(view); row.addStretch(1)
    pop.extra.addLayout(row)
    zrow = QHBoxLayout(); zrow.setSpacing(10)
    from PySide6.QtWidgets import QLabel
    zl = QLabel(); zl.setPixmap(_icons.pixmap("search", 16, T.TEXT3))
    zrow.addWidget(zl)
    slider = QSlider(Qt.Horizontal)
    slider.setAccessibleName("Zoom")
    slider.setRange(100, round(P.MAX_ZOOM * 100))
    slider.setValue(round(view.zoom * 100))
    slider.valueChanged.connect(lambda v: abs(v / 100 - view.zoom) > 0.004 and view.set_zoom(v / 100))
    view.moved.connect(lambda: slider.blockSignals(True) or slider.setValue(round(view.zoom * 100))
                       or slider.blockSignals(False))
    zrow.addWidget(slider, 1)
    pop.extra.addLayout(zrow)
    done = {}
    pop.add_button("Cancel", "back", pop.reject)
    def use():
        done["v"] = (view.x, view.y, view.zoom)
        pop.accept()
    ok = pop.add_button("Use this picture", "ok", use)
    ok.setDefault(True)
    pop.run()
    if "v" not in done:
        return None
    P.set_crop(char, *done["v"])
    return done["v"]
