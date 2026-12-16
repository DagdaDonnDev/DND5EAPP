"""Putting a picture under a DM screen map (desktop).

A battle map found elsewhere (a picture, with or without a grid drawn on
it) goes under a floor, scaled so its squares are the map's 5-ft squares.
For a picture with a grid, the grid is found by looking for the evenly
spaced lines across it; the DM can line it up by hand too (drag across a
few of its squares). For one without, the DM says how wide it is, or
measures something on it of known length.
"""
import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

MAX_SIDE = 900          # the picture is looked at no bigger than this


def _profile(img: QImage, axis: str) -> list:
    """How strongly each column (axis "x") or row ("y") of the picture is a
    thin line: the jump in brightness to its neighbours, added up along it."""
    w, h = img.width(), img.height()
    bpl = img.bytesPerLine()
    data = bytes(img.constBits())[:bpl * h]
    if axis == "x":
        acc = [0] * w
        for y in range(0, h, 2):
            row = data[y * bpl:y * bpl + w]
            d = [abs(a - b) for a, b in zip(row, row[1:])]
            acc = [s + v for s, v in zip(acc, d + [0])]
        return acc
    acc = [0] * h
    prev = data[0:w]
    for y in range(1, h):
        row = data[y * bpl:y * bpl + w]
        acc[y - 1] = sum(abs(a - b) for a, b in zip(row[::2], prev[::2]))
        prev = row
    return acc


def _detrend(p, win=9):
    """The profile less its local average, so slow light and shade don't
    count, only the sharp lines."""
    n = len(p)
    out = []
    half = win // 2
    run = sum(p[:win])
    for i in range(n):
        lo, hi = max(0, i - half), min(n, i + half + 1)
        avg = sum(p[lo:hi]) / (hi - lo) if (i < half or i + half + 1 > n) else run / win
        if half <= i < n - half - 1:
            run += p[i + half + 1] - p[i - half]
        out.append(max(0.0, p[i] - avg))
    return out


def _comb(p, period, phase):
    """The profile's strength at phase, phase + period, ...: high when the
    lines fall on a grid that spaced."""
    n = len(p)
    total, k = 0.0, 0
    x = phase
    while x < n - 1:
        i = int(x)
        f = x - i
        total += max(p[i] * (1 - f) + p[i + 1] * f, p[i], p[i + 1] if f > 0.5 else 0)
        k += 1
        x += period
    return total / max(1, k)


def _best_period(p, lo, hi):
    """(period, phase, how sure) for the evenly spaced lines in a profile."""
    n = len(p)
    # a little blur, so a line that drifts a pixel still counts
    p = [(p[max(0, i - 1)] + 2 * p[i] + p[min(n - 1, i + 1)]) / 4 for i in range(n)]
    mean = sum(p) / max(1, n) or 1e-9
    def score_at(period):
        return max((_comb(p, period, phase), phase) for phase in range(int(period) + 1))
    scores = {}
    per = float(lo)
    while per <= hi:
        scores[per] = score_at(per)
        per += 0.25
    if not scores:
        return None
    period = max(scores, key=lambda k: scores[k][0])
    score, phase = scores[period]
    # a grid of 2 squares fits a 1-square grid too (and a 1-square grid
    # every other line): if a half or a third of it does nearly as well,
    # that's the grid
    changed = True
    while changed:
        changed = False
        for div in (2, 3):
            near = [k for k in scores if abs(k - period / div) <= 0.5]
            if not near:
                continue
            k = max(near, key=lambda k: scores[k][0])
            if scores[k][0] >= score * 0.55:
                period = k
                score, phase = scores[k]
                changed = True
                break
    # fine: a period with a fraction, so the lines don't drift apart over
    # twenty squares
    best = (period, phase % period, score)
    for step in range(-20, 21):
        per = period + step * 0.05
        if per < lo * 0.9:
            continue
        for ph in [phase % period + d * 0.25 for d in range(-8, 9)]:
            if ph < 0:
                continue
            s = _comb(p, per, ph)
            if s > best[2]:
                best = (per, ph, s)
    period, phase, score = best
    return period, phase % period, score / mean


def detect_grid(img: QImage):
    """A grid drawn on the picture: {"across", "down" (squares, with
    fractions), "x0", "y0" (where the first line is, as a fraction of a
    square), "sure" (how clear it was)}, or None if there isn't one."""
    if img is None or img.isNull():
        return None
    f = min(1.0, MAX_SIDE / max(img.width(), img.height()))
    g = img.convertToFormat(QImage.Format_Grayscale8)
    if f < 1.0:
        g = g.scaled(round(img.width() * f), round(img.height() * f), Qt.IgnoreAspectRatio,
                     Qt.SmoothTransformation)
    w, h = g.width(), g.height()
    lo = max(8, min(w, h) // 60)
    hi = max(lo + 2, min(w, h) // 5)
    px = _detrend(_profile(g, "x"))
    py = _detrend(_profile(g, "y"))
    bx = _best_period(px, lo, hi)
    by = _best_period(py, lo, hi)
    if not bx or not by:
        return None
    (perx, phx, sx), (pery, phy, sy) = bx, by
    # a grid has square squares, and stands out on both axes
    if abs(perx - pery) > 0.06 * max(perx, pery) or min(sx, sy) < 2.2:
        return None
    period = (perx + pery) / 2
    # most battle maps are a whole number of squares across: if it's close,
    # take that
    for side in (w, h):
        n = round(side / period)
        if n and abs(side / period - n) < 0.25:
            period = side / n
            break
    phx, phy = phx % period, phy % period
    if phx > period * 0.85:
        phx -= period
    if phy > period * 0.85:
        phy -= period
    return {"across": w / period, "down": h / period,
            "x0": phx / period, "y0": phy / period, "sure": min(sx, sy), "px": period / f}


def setup_picture(page, title=None):
    """Ask for a picture and how big it is. ({"file", "x", "y", "w",
    "opacity"}, hide the map's grid: True/False/None) or None. title, a
    list: the file's name (without its ending) is put in it."""
    from PySide6.QtWidgets import QCheckBox, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QSpinBox
    from dnd_app.core import dm_screen as dm
    from dnd_app.ui_desktop.popups import Popup, Tell
    from dnd_app.ui_desktop.shared import h as _h
    from dnd_app.ui_desktop.style.theme import FS_SMALL, TEXT2
    path, _f = QFileDialog.getOpenFileName(page, "A picture to put under the map", "",
                                           "Pictures (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")
    if not path:
        return None
    img = QImage(path)
    if img.isNull():
        Tell.warning(page, "Can't open that", "That file isn't a picture this can read.")
        return None
    name = dm.import_image(path)
    if title is not None:
        import os
        title.append(os.path.splitext(os.path.basename(path))[0].replace("_", " ").strip() or "Map")
    found = detect_grid(img)
    if found:
        d = Popup(page, "It has a grid",
                  f"It looks like {found['across']:.0f} × {found['down']:.0f} squares "
                  f"({found['across'] * 5:.0f} × {found['down'] * 5:.0f} ft). If that's off, change it "
                  "here, or use Line up with its grid after.")
    else:
        d = Popup(page, "How big is it?",
                  "No grid was found on it. Say how wide the place it shows is; to get it exact after, "
                  "use Measure something on it (a 5-ft door, a 10-ft road).")
    row = QHBoxLayout()
    row.addWidget(_h("Squares across" if found else "Width in feet", TEXT2, FS_SMALL, wrap=False))
    if found:
        box = QDoubleSpinBox(); box.setRange(1, 200); box.setDecimals(2); box.setSingleStep(1)
        box.setValue(round(found["across"], 2))
    else:
        box = QSpinBox(); box.setRange(10, 1000); box.setSingleStep(5)
        # a full-size battle map is often about 70 pixels to the square; a
        # smaller copy of one says nothing, so guess a usual 30 squares
        box.setValue(max(10, round(img.width() / 70) * 5) if img.width() >= 1400 else 150)
        box.setSuffix(" ft")
    box.setAccessibleName("Size")
    row.addWidget(box, 1)
    d.extra.addLayout(row)
    hide = QCheckBox("Hide the map's grid (the picture has its own)")
    hide.setChecked(bool(found))
    d.extra.addWidget(hide)
    d.add_button("Cancel", "back", d.reject)
    d.add_button("Use it", "ok", d.accept).setDefault(True)
    if d.run() != QDialog.Accepted:
        return None
    if found:
        w = box.value()
        k = w / found["across"]
        x, y = -found["x0"] * k, -found["y0"] * k      # its grid on the map's
    else:
        w = box.value() / 5
        x = y = 0.0
    return {"file": name, "x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "opacity": 1.0}, hide.isChecked()


# ── the block editor ────────────────────────────────────────────────────────

from PySide6.QtCore import QPointF, Signal       # noqa: E402
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF     # noqa: E402
from PySide6.QtWidgets import QWidget            # noqa: E402


class PropCube(QWidget):
    """A block drawn in 3D (a box, cylinder, sphere, cone or pyramid), to
    turn (drag) and to click a face of: each click goes solid → see-through
    → open. Emits (face, state), face 0-3 the sides (back, right, front,
    left; a round one's side all the way round is 0) and 4 the top."""

    face_changed = Signal(int, str)
    STATES = ("solid", "clear", "open")

    def __init__(self, pr, parent=None):
        super().__init__(parent)
        from dnd_app.core import dm_map as M
        self.M = M
        self.pr = pr
        self.yaw = 30.0
        self.pitch = 32.0
        self._drag = None
        self._hover = None
        self.setMinimumHeight(190)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click a side or the top to change it: solid, see-through, open. Drag to turn the block.")
        self.setAccessibleName("The block's sides and top")

    def states(self):
        return self.M.prop_sides(self.pr) + [self.M.prop_top(self.pr)]

    def _faces(self):
        """[(face, polygon, depth, shade)] far to near: shade how much darker
        it's drawn, lit from up and to the left."""
        M = self.M
        shape = M.prop_shape(self.pr)
        w, d, h = (max(0.5, float(self.pr.get(k, 5))) for k in ("w", "d", "h"))
        big = max(w, d, h)
        w, d, h = (max(v, big * 0.22) for v in (w, d, h))     # thin ones stay clickable
        k = min(self.width(), (self.height() - 20) * 1.4) * 0.42 / big
        a, p = math.radians(self.yaw), math.radians(self.pitch)
        cx, cy = self.width() / 2, (self.height() - 20) / 2 + h * k * math.cos(p) / 2

        def rot(x, y, z):
            return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z)

        def scr(v):
            xr, yr, z = v
            return QPointF(cx + xr * k, cy + (yr * math.sin(p) - z * math.cos(p)) * k)

        light = (-0.45, -0.35, 0.82)
        faces = []

        def add(face, pts3):
            r = [rot(*q) for q in pts3]
            depth = sum(yr * math.cos(p) + z * math.sin(p) for _x, yr, z in r) / len(r)
            # its normal, for the shading
            (ax, ay, az), (bx, by, bz), (qx, qy, qz) = r[0], r[1], r[-1]
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = qx - ax, qy - ay, qz - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            n = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
            lam = abs(nx * light[0] + ny * light[1] + nz * light[2]) / n
            faces.append((face, QPolygonF([scr(q) for q in r]), depth, int(175 - 75 * lam)))

        if shape in ("box", "pyramid"):
            ring = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
            for i in range(4):
                (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % 4]
                if shape == "box":
                    add(i, [(x0, y0, 0), (x1, y1, 0), (x1, y1, h), (x0, y0, h)])
                else:
                    add(i, [(x0, y0, 0), (x1, y1, 0), (0, 0, h)])
            if shape == "box":
                add(4, [(x, y, h) for x, y in ring])
        elif shape in ("cylinder", "cone"):
            n = 16
            ring = [(w / 2 * math.cos(2 * math.pi * i / n), d / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]
            for i in range(n):
                (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
                if shape == "cylinder":
                    add(0, [(x0, y0, 0), (x1, y1, 0), (x1, y1, h), (x0, y0, h)])
                else:
                    add(0, [(x0, y0, 0), (x1, y1, 0), (0, 0, h)])
            if shape == "cylinder":
                add(4, [(x, y, h) for x, y in ring])
        else:   # a sphere (or a dome, squashed), low poly
            lat, lon = 6, 12

            def at(i, j):
                t = math.pi * i / lat - math.pi / 2
                f = 2 * math.pi * j / lon
                return (w / 2 * math.cos(t) * math.cos(f), d / 2 * math.cos(t) * math.sin(f), h / 2 + h / 2 * math.sin(t))
            for i in range(lat):
                for j in range(lon):
                    pts = [at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)]
                    add(0, pts if i else [pts[0], pts[2], pts[3]])
        faces.sort(key=lambda f: f[2] + (0.01 if f[0] == 4 else 0))
        return faces

    def paintEvent(self, _e):
        from dnd_app.ui_desktop.style.theme import BORDER, SURF2, TEXT2
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        bg = QColor(SURF2); bg.setAlpha(235)
        p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(bg)
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 8, 8)
        from PySide6.QtGui import QFont
        f = QFont(); f.setPixelSize(13); p.setFont(f); p.setPen(QColor(TEXT2))
        p.drawText(self.rect().adjusted(8, 0, -8, -6), Qt.AlignBottom | Qt.AlignHCenter,
                   "Click a face to change it")
        col = QColor(self.pr.get("colour") or "#8d6e4c")
        states = self.states()
        for face, poly, _z, shade in self._faces():
            st = states[face]
            c = col.darker(shade) if face < 4 else col.lighter(115)
            hot = face == self._hover
            if st == "solid":
                p.setBrush(c); p.setPen(QPen(c.darker(135), 1))
            elif st == "clear":
                fill = QColor(c); fill.setAlpha(70)
                p.setBrush(QBrush(fill)); p.setPen(QPen(c.lighter(140), 1.2))
            else:
                p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(TEXT2), 1.2, Qt.DotLine))
            if hot:
                p.setPen(QPen(QColor("#22b8cf"), 2.5, Qt.SolidLine if st != "open" else Qt.DashLine))
            p.drawPolygon(poly)
            if st == "clear":
                # see-through: thin bars across it
                p.save(); path = poly
                from PySide6.QtGui import QPainterPath
                clip = QPainterPath(); clip.addPolygon(path); p.setClipPath(clip)
                p.setPen(QPen(c.lighter(160), 1))
                r = path.boundingRect()
                x = r.left()
                while x < r.right() + r.height():
                    p.drawLine(QPointF(x, r.top()), QPointF(x - r.height(), r.bottom()))
                    x += 7
                p.restore()
        p.end()

    def _face_at(self, pos):
        for face, poly, _z, _s in reversed(self._faces()):     # nearest first
            if poly.containsPoint(pos, Qt.OddEvenFill):
                return face
        return None

    def mousePressEvent(self, e):
        self._drag = (e.position().x(), self.yaw, False)

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            x0, yaw0, moved = self._drag
            if moved or abs(pos.x() - x0) > 4:
                self.yaw = (yaw0 - (pos.x() - x0) * 0.8) % 360
                self._drag = (x0, yaw0, True)
                self.update()
                return
        face = self._face_at(pos)
        if face != self._hover:
            self._hover = face
            self.update()

    def mouseReleaseEvent(self, e):
        moved = self._drag is not None and self._drag[2]
        self._drag = None
        if moved or e.button() != Qt.LeftButton:
            return
        face = self._face_at(e.position())
        if face is not None:
            st = self.states()[face]
            nxt = self.STATES[(self.STATES.index(st) + 1) % 3]
            self.face_changed.emit(face, nxt)

    def leaveEvent(self, _e):
        self._hover = None
        self.update()
