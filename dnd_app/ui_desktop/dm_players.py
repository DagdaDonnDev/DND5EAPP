"""The players' window (desktop): the map as the party knows it, for a TV
or a second screen.

What it shows is what the DM last chose to show ("Show players"): the DM
can move things, put monsters down and cast a Fireball on their own map
first, then show it all at once. With Live on, every change shows at once.
A new turn always shows (the round and whose turn it is).

Fog of war: squares the party has never seen are black, squares seen
before are dimmed (and show no monsters), and what they see now is clear:
in light, or in darkvision (greyed). Walls, closed doors, traced walls and
trees block sight (core/dm_vision.py).

The DM moves the players' camera there: drag with the right button to
move it, with the middle button to turn it, the wheel to zoom. A click
there, or an Alt+click on the DM's map, puts down a ping both can see.
In 3D ("Their map in 3D" on the DM's Players' window menu) the camera
follows the DM's 3D camera each time the view is sent.
"""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from dnd_app.core import dm_map as M
from dnd_app.core import dm_vision as V

PING_SECONDS = 2.5
BACK = "#07090c"
INK = "#f1f3f5"
INK2 = "#c1c7d0"
GOLD = "#fcc419"


# ── what's shown ────────────────────────────────────────────────────────────

class Snapshot:
    """A copy of the map and the fight as the players are to see them."""

    def __init__(self, page, eyes=None):
        screen = page.screen
        m, fid = page.map(), page.fid()
        self.map_id, self.fid = m["id"], fid
        self.title = screen.campaign
        # whose eyes: the party's pieces on this floor (or one of them)
        viewers = []
        for pc in m["pieces"]:
            if pc.get("floor") != fid or not pc.get("pc") or (eyes and pc["pc"] != eyes):
                continue
            rec, _mx, _n = page.record(pc)
            if rec is not None and rec.get("hp", 1) <= 0:
                continue                      # knocked out: sees nothing
            st = screen._stats(pc["pc"]) or {}
            cx, cy = M.piece_centre(pc)
            viewers.append((cx, cy, int(st.get("darkvision") or 0)))
        view = V.players_view(m, fid, viewers)
        self.darkvision = max((v[2] for v in viewers), default=0)
        self.seen, self.known = view["seen"], view["known"]
        self.fog_on = V.fog(m)["on"]
        self.m = M.clone(m)
        self.m.pop("fog", None)
        # the areas the DM hasn't hidden; the lights aren't drawn for them
        self.m["areas"] = [a for a in self.m["areas"] if not a.get("hidden")]
        # only the marks the DM shares; the twinkles all show
        self.m["marks"] = [mk for mk in self.m.get("marks", []) if mk.get("who") == "all"]
        self.twinkles = any(tw.get("floor") == fid for tw in self.m.get("twinkles", []))
        self.records = {}
        self.entries = {}
        self.shown = set()
        for pc in self.m["pieces"]:
            rec, mx, name = page.record(pc)
            self.records[pc["id"]] = (M.clone(rec) if rec is not None else None, mx, name)
            if pc.get("entry"):
                e = page.entry(pc["entry"])
                if e is not None:
                    self.entries[e["id"]] = {k: e.get(k) for k in ("id", "kind", "piece", "name")}
            if pc.get("floor") != fid:
                continue
            conds = (rec or {}).get("conds", [])
            if pc.get("pc"):
                self.shown.add(pc["id"])         # the party always know where they are
            elif not pc.get("hidden") and "Invisible" not in conds and \
                    M.piece_cells(pc) & set(self.seen):
                self.shown.add(pc["id"])
        self.turn = None
        self.round = 0
        self.order = []
        self.set_turn(page)

    def set_turn(self, page):
        """The round, whose turn it is, and the initiative strip."""
        screen = page.screen
        init = screen.state["init"]
        self.round = init.get("round", 0)
        cur = screen._current_entry()
        self.turn = None
        if cur is not None:
            self.turn = ("pc", cur["key"]) if cur.get("kind") == "pc" else ("entry", cur["id"])
        on_map = {}
        for pc in self.m["pieces"]:
            on_map[("pc", pc["pc"]) if pc.get("pc") else ("entry", pc.get("entry"))] = pc
        self.order = []
        for e in init["order"]:
            ident = ("pc", e["key"]) if e.get("kind") == "pc" else ("entry", e["id"])
            pc = on_map.get(ident)
            known = e.get("kind") == "pc" or (pc is not None and pc["id"] in self.shown)
            rec, mx, name = screen._record(e)
            hp = (rec or {}).get("hp", 1)
            self.order.append({"name": name if known else "?", "now": ident == self.turn,
                               "ally": e.get("kind") == "ally", "pc": e.get("kind") == "pc",
                               "key": e.get("key"), "piece": e.get("piece", "pawn"), "known": known,
                               "down": known and hp <= 0,
                               "bloodied": known and bool(mx) and 0 < hp <= mx // 2})

    def turn_name(self):
        now = next((o for o in self.order if o["now"]), None)
        if now is None or not self.round:
            return ""
        return f"Round {self.round} · " + ("Their turn" if now["name"] == "?" else f"{now['name']}'s turn")


# ── the players' map ────────────────────────────────────────────────────────

class ViewCanvas(QWidget):
    """The players' map: drawn from a Snapshot, moved by the DM."""

    def __init__(self, link, parent=None):
        super().__init__(parent)
        from dnd_app.ui_desktop.dm_map import Board
        self.link = link
        self.board = Board()
        self.scale, self.ox, self.oy, self.rot = 30.0, 20.0, 20.0, 0.0
        self._pan = self._turn = None
        self._fitted = False
        self.setMouseTracking(True)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName("The players' map")

    # the same camera as the DM's map
    def to_s(self, x, y):
        return QPointF(x * self.scale, y * self.scale)

    def to_w(self, x, y):
        a = math.radians(self.rot)
        px, py = x * self.scale, y * self.scale
        return QPointF(self.ox + px * math.cos(a) - py * math.sin(a), self.oy + px * math.sin(a) + py * math.cos(a))

    def to_u(self, pt):
        a = math.radians(-self.rot)
        dx, dy = pt.x() - self.ox, pt.y() - self.oy
        return ((dx * math.cos(a) - dy * math.sin(a)) / self.scale, (dx * math.sin(a) + dy * math.cos(a)) / self.scale)

    def _keep(self, u, at):
        w = self.to_w(*u)
        self.ox += at.x() - w.x(); self.oy += at.y() - w.y()

    def centre_on(self, x, y):
        self._keep((x, y), QPointF(self.width() / 2, self.height() / 2))
        self.update()

    def fit(self):
        snap = self.link.snap
        if snap is None or self.width() < 50:
            return
        m = snap.m
        # the part of the floor they know, else all of it
        cells = snap.known | set(snap.seen) if snap.fog_on else set()
        if cells:
            xs = [x for x, _y in cells]; ys = [y for _x, y in cells]
            x0, y0, x1, y1 = min(xs), min(ys), max(xs) + 1, max(ys) + 1
        else:
            x0, y0, x1, y1 = 0, 0, m["w"], m["h"]
        s = min((self.width() - 40) / max(1, x1 - x0), (self.height() - 40) / max(1, y1 - y0))
        self.scale = max(4.0, min(90.0, s))
        self.rot = 0.0
        self._keep(((x0 + x1) / 2, (y0 + y1) / 2), QPointF(self.width() / 2, self.height() / 2))
        self.update()

    def copy_view(self, other):
        """Show what the DM's map shows: the same middle, turn and spread."""
        f = min(self.width() / max(1, other.width()), self.height() / max(1, other.height()))
        self.scale = max(4.0, min(160.0, other.scale * f))
        self.rot = other.rot
        self._keep(other.to_u(QPointF(other.width() / 2, other.height() / 2)),
                   QPointF(self.width() / 2, self.height() / 2))
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self._fitted and self.width() > 100 and self.link.snap is not None:
            self._fitted = True
            self.fit()
        v = getattr(self.window(), "view3d", None)
        if v is not None:
            v.setGeometry(self.rect())

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(BACK))
        snap = self.link.snap
        if snap is not None and self.link.three_d and getattr(self.window(), "view3d", None) is not None:
            p.end()
            return
        if snap is None:
            f = QFont(); f.setPixelSize(22); f.setBold(True); p.setFont(f)
            p.setPen(QColor(INK2))
            p.drawText(self.rect(), Qt.AlignCenter, "Waiting for the DM")
            p.end()
            return
        p.translate(self.ox, self.oy)
        p.rotate(self.rot)
        ctx = {"m": snap.m, "fid": snap.fid, "entry": snap.entries.get,
               "record": lambda pc: snap.records.get(pc["id"], (None, 0, "?")),
               "char": self.link.page.screen._char, "stats": self.link.page.screen._stats,
               "sel": frozenset(), "turn": snap.turn, "ghost": False,
               "show_piece": lambda pc: pc["id"] in snap.shown,
               "fog": lambda pp, view: paint_fog(pp, view, snap.m, snap.seen, snap.known, snap.fog_on),
               "marks": "shared", "phase": time.monotonic(),
               "dark_fill": None if snap.fog_on else (235, 150)}
        self.board.paint(p, self, ctx)
        paint_pings(p, self, self.link.pings, snap.map_id, snap.fid)
        p.end()

    # the DM moves it here as on their own map
    def mousePressEvent(self, e):
        pos = e.position()
        if e.button() == Qt.RightButton:
            self._pan = (pos, self.ox, self.oy)
        elif e.button() == Qt.MiddleButton:
            self._turn = (pos.x(), self.rot, self.to_u(QPointF(self.width() / 2, self.height() / 2)))
        elif e.button() == Qt.LeftButton and self.link.snap is not None:
            self.link.ping(self.link.snap.map_id, self.link.snap.fid, *self.to_u(pos))

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self._pan is not None:
            start, ox, oy = self._pan
            self.ox, self.oy = ox + pos.x() - start.x(), oy + pos.y() - start.y()
            self.update()
        elif self._turn is not None:
            x0, rot0, mid = self._turn
            rot = rot0 + (pos.x() - x0) * 0.4
            near = round(rot / 90) * 90
            self.rot = (near if abs(rot - near) < 3 else rot) % 360
            self._keep(mid, QPointF(self.width() / 2, self.height() / 2))
            self.update()

    def mouseReleaseEvent(self, e):
        self._pan = self._turn = None

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120
        if steps:
            pos = e.position()
            u = self.to_u(pos)
            self.scale = max(4.0, min(160.0, self.scale * (1.15 ** steps)))
            self._keep(u, pos)
            self.update()


def _runs(m, test):
    """Rows of squares where test(x, y) is true, joined into runs."""
    for y in range(m["h"]):
        x = 0
        while x < m["w"]:
            if test(x, y):
                x1 = x
                while x1 + 1 < m["w"] and test(x1 + 1, y):
                    x1 += 1
                yield x, y, x1 + 1
                x = x1 + 1
            else:
                x += 1


def paint_fog(p, view, m, seen, known, on, preview=False):
    """Black where the party has never seen, dimmed where they saw before,
    greyed where only darkvision shows it. (preview: lighter, over the
    DM's own map.)"""
    if not on:
        return
    p.save(); p.setPen(Qt.NoPen)
    layers = (
        (lambda x, y: (x, y) not in seen and (x, y) not in known, QColor(0, 0, 0, 150 if preview else 255)),
        (lambda x, y: (x, y) not in seen and (x, y) in known, QColor(0, 0, 0, 70 if preview else 160)),
        (lambda x, y: seen.get((x, y)) == "grey", QColor(30, 36, 48, 40 if preview else 120)),
        (lambda x, y: seen.get((x, y)) == "dim", QColor(0, 0, 0, 25 if preview else 70)),
    )
    for test, col in layers:
        p.setBrush(col)
        for x0, y, x1 in _runs(m, test):
            p.drawRect(QRectF(view.to_s(x0, y), view.to_s(x1, y + 1)).adjusted(-0.4, -0.4, 0.4, 0.4))
    p.restore()


def paint_pings(p, view, pings, map_id, fid):
    now = time.monotonic()
    for mid, f, x, y, t in pings:
        if mid != map_id or f != fid:
            continue
        age = (now - t) / PING_SECONDS
        if not 0 <= age < 1:
            continue
        c = view.to_s(x, y)
        for k in (0.0, 0.33):
            a = (age + k) % 1
            col = QColor(GOLD); col.setAlphaF(max(0.0, 1 - a))
            p.setPen(QPen(col, 3)); p.setBrush(Qt.NoBrush)
            r = view.scale * (0.3 + a * 1.4)
            p.drawEllipse(c, r, r)
        col = QColor(GOLD); col.setAlphaF(max(0.0, 1 - age))
        p.setPen(Qt.NoPen); p.setBrush(col)
        p.drawEllipse(c, max(4.0, view.scale * 0.12), max(4.0, view.scale * 0.12))


# ── the window ──────────────────────────────────────────────────────────────

class PlayersWindow(QWidget):
    def __init__(self, link):
        super().__init__(None, Qt.Window)
        self.link = link
        self.setWindowTitle(f"{link.page.screen.campaign} · players")
        self.setObjectName("dmPlayersWindow")
        self.setStyleSheet(f"QWidget#dmPlayersWindow{{background:{BACK};}}"
                           f"QLabel{{background:transparent;border:none;color:{INK};}}")
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        top = QWidget(); top.setObjectName("dmPlayersTop")
        top.setStyleSheet(f"QWidget#dmPlayersTop{{background:#11151b;border-bottom:1px solid #2b313b;}}")
        tl = QHBoxLayout(top); tl.setContentsMargins(18, 8, 18, 8); tl.setSpacing(10)
        self.banner = QLabel(""); self.banner.setObjectName("dmPlayersBanner")
        self.banner.setStyleSheet(f"color:{GOLD};font-size:22px;font-weight:800;")
        tl.addWidget(self.banner)
        tl.addStretch(1)
        lay.addWidget(top)
        self.canvas = ViewCanvas(link, self)
        lay.addWidget(self.canvas, 1)
        # the turn order, on the right over the map (the DM picks how much: off, names, names and bloodied)
        self.order_panel = QWidget(self.canvas); self.order_panel.setObjectName("dmPlayersOrder")
        self.order_panel.setStyleSheet("QWidget#dmPlayersOrder{background:#f0161922;border:1px solid #50556d;"
                                       "border-radius:12px;} QLabel{background:transparent;border:none;}")
        self.order_lay = QVBoxLayout(self.order_panel); self.order_lay.setContentsMargins(0, 0, 0, 6)
        self.order_lay.setSpacing(0)
        self.order_panel.hide()
        self.view3d = None
        QShortcut(QKeySequence("F11"), self, self.toggle_full)
        QShortcut(QKeySequence("Escape"), self, lambda: self.isFullScreen() and self.showNormal())
        self.resize(1280, 760)

    def toggle_full(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def open(self):
        """Full screen on a second screen if there is one, else a window."""
        screens = QGuiApplication.screens()
        here = self.link.page.screen.window().screen()
        other = next((s for s in screens if s is not here), None)
        if other is not None:
            self.setScreen(other)
            self.move(other.geometry().topLeft())
            self.showFullScreen()
        else:
            self.show()
        self.raise_()

    def show_snapshot(self, snap, refit=False):
        self.banner.setText(snap.turn_name())
        self.banner.setVisible(bool(snap.turn_name()))
        self._fill_order(snap)
        if refit or not self.canvas._fitted:
            self.canvas._fitted = True
            QTimer.singleShot(0, self.canvas.fit)
        self.canvas.update()
        if self.link.three_d:
            self.set_3d(True)

    def _fill_order(self, snap):
        """The turn order: whoever's turn it is first, each with their piece or
        portrait; those they haven't seen aren't listed."""
        from dnd_app.ui_desktop.dm_screen import PieceIcon
        from dnd_app.ui_desktop.portrait import PortraitView
        while self.order_lay.count():
            it = self.order_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        mode = getattr(self.link, "turn_mode", "bloodied")
        if mode == "off" or not snap.round:
            self.order_panel.hide()
            return
        head = QWidget(); hl = QHBoxLayout(head); hl.setContentsMargins(14, 10, 14, 10)
        t = QLabel("TURN ORDER"); t.setStyleSheet(f"color:{GOLD};font-size:15px;font-weight:800;")
        hl.addWidget(t); hl.addStretch(1)
        r = QLabel(f"Round {snap.round}"); r.setStyleSheet("color:#a8a4c8;font-size:13px;")
        hl.addWidget(r)
        head.setStyleSheet("border-bottom:1px solid #2e3346;")
        self.order_lay.addWidget(head)
        i = next((n for n, o in enumerate(snap.order) if o["now"]), 0)
        rows = [o for o in snap.order[i:] + snap.order[:i] if o["known"]]
        room = max(3, (self.canvas.height() - 120) // 48)
        screen = self.link.page.screen
        for n, o in enumerate(rows[:room]):
            w = QWidget(); w.setObjectName("dmOrderRow")
            w.setStyleSheet("QWidget#dmOrderRow{" + ("background:#22f2cb5e;border-left:3px solid #f2cb5e;"
                                                     if o["now"] else "border-bottom:1px solid #22263a;") + "}")
            rl = QHBoxLayout(w); rl.setContentsMargins(12, 6, 12, 6); rl.setSpacing(10)
            if o["pc"]:
                rl.addWidget(PortraitView(screen._char(o["key"]) or {"name": o["name"]}, 30))
            else:
                rl.addWidget(PieceIcon(o["piece"], o["ally"], 30))
            nm = QLabel(o["name"])
            nm.setStyleSheet(f"color:{GOLD if o['now'] else ('#868e96' if o['down'] else INK)};"
                             f"font-size:{17 if o['now'] else 15}px;font-weight:{800 if o['now'] else 600};")
            rl.addWidget(nm, 1)
            tag = ("NOW", "#f2cb5e", "#1a1400") if o["now"] else ("NEXT", "#2e3346", INK) if n == 1 else None
            if mode == "bloodied" and not o["pc"]:
                if o["down"]:
                    tag = tag if o["now"] else ("DOWN", "#495057", INK)
                elif o["bloodied"] and not o["now"]:
                    tag = ("BLOODIED", "#33ff6b6b", "#ff8787")
            if tag:
                lb = QLabel(tag[0])
                lb.setStyleSheet(f"background:{tag[1]};color:{tag[2]};font-size:11px;font-weight:800;"
                                 f"border-radius:6px;padding:2px 7px;")
                rl.addWidget(lb)
            self.order_lay.addWidget(w)
        if len(rows) > room:
            more = QLabel(f"+ {len(rows) - room} more"); more.setStyleSheet("color:#a8a4c8;font-size:13px;padding:6px 14px;")
            self.order_lay.addWidget(more)
        self.order_panel.setFixedWidth(330)
        self.order_panel.show()
        self._order_h = self.canvas.height()
        QTimer.singleShot(0, self._settle_order)

    def _settle_order(self):
        self.order_lay.activate()
        self.order_panel.setFixedHeight(self.order_lay.sizeHint().height())
        self._move_order()

    def _move_order(self):
        if self.order_panel.isVisible():
            self.order_panel.move(self.canvas.width() - self.order_panel.width() - 14, 14)
            self.order_panel.raise_()

    def _place_order(self):
        snap = self.link.snap
        if snap is not None and self.order_panel.isVisible() and self.canvas.height() != getattr(self, "_order_h", 0):
            self._fill_order(snap)          # as many rows as now fit
        else:
            self._move_order()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._place_order)

    def lost_3d(self):
        """3D stopped working here (map_3d): their map goes back to 2D."""
        self.link.three_d = False
        self.set_3d(False)
        if self.view3d is not None:
            self.view3d.deleteLater()
            self.view3d = None

    def set_3d(self, on):
        """Their map in 3D (or back to 2D)."""
        from dnd_app.ui_desktop import map_3d
        if on and self.view3d is None:
            self.view3d = map_3d.make_view(self, self.canvas)
            if self.view3d is None:
                self.link.three_d = False
                on = False
            else:
                self.view3d.set_back(BACK)
                self.view3d.setGeometry(self.canvas.rect())
        if self.view3d is not None:
            self.view3d.setVisible(bool(on))
            if on:
                self.view3d.refresh()
        self.canvas.update()

    # what the 3D view shows: the snapshot, as the 2D view does
    def scene_3d(self):
        from dnd_app.core import dm_mesh as D
        snap = self.link.snap
        if snap is None:
            return None
        board = self.canvas.board
        m = snap.m
        sc = D.build(m, snap.fid, area_cells=lambda a: board.area_cells(m, a), seen=snap.seen,
                     known=snap.known, shown=snap.shown, dm=False, turn=snap.turn,
                     record=lambda pc: snap.records.get(pc["id"], (None, 0, "?")), entry=snap.entries.get,
                     stats=self.link.page.screen._stats, darkness=board.dark_cells(m, snap.fid),
                     darkvision=getattr(snap, "darkvision", 0))
        sc["map_id"] = snap.map_id
        sc["floor_y"] = D.floor_y(m, snap.fid)
        img = sc.get("picture")
        if img:
            pix = board.image(img.get("file"))
            if pix is not None:
                q = pix.toImage()
                if max(q.width(), q.height()) > 2048:
                    q = q.scaled(2048, 2048, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                w = img.get("w", m["w"])
                sc["picture_image"] = q
                sc["picture_key"] = img.get("file")
                sc["picture_rect"] = (img.get("x", 0), img.get("y", 0), w, w * q.height() / max(1, q.width()))
        return sc

    def portrait_image(self, key):
        from dnd_app.ui_desktop.map_3d import portrait_disc
        char = self.link.page.screen._char(key) or {"name": key}
        return portrait_disc(char, self.canvas.board.picture(char))

    def closeEvent(self, e):
        self.link.window_closed()
        super().closeEvent(e)


# ── the DM's side ───────────────────────────────────────────────────────────

class PlayersLink:
    """Between the DM's map and the players' window: what's been shown, what
    hasn't yet, and the players' camera."""

    def __init__(self, page):
        self.page = page
        self.window = None
        self.snap = None
        self.pending = False
        self.live = False
        self.eyes = None             # a character's key, or None for the whole party
        self.follow = False          # the camera goes to whoever's turn it is
        self.turn_mode = page.screen.state.get("turn_mode", "bloodied")   # the turn order on their screen
        self.preview = False         # the players' fog over the DM's map
        self.three_d = False         # their map in 3D
        self.pings = []
        self._live_timer = QTimer(); self._live_timer.setSingleShot(True); self._live_timer.setInterval(250)
        self._live_timer.timeout.connect(self.publish)
        self._ping_timer = QTimer(); self._ping_timer.setInterval(33)
        self._ping_timer.timeout.connect(self._tick)
        self._turn_key = None
        self._shown_print = None
        # the twinkles on their map glint
        self._twinkle_timer = QTimer(); self._twinkle_timer.setInterval(60)
        self._twinkle_timer.timeout.connect(self._twinkle)

    def is_open(self):
        return self.window is not None and self.window.isVisible()

    def open(self):
        if self.window is None:
            self.window = PlayersWindow(self)
        if self.snap is None:
            self.publish()
        self.window.open()
        if self.snap is not None and self.snap.twinkles:
            self._twinkle_timer.start()
        self.page.players_state()

    def close(self):
        if self.window is not None:
            self.window.close()

    def window_closed(self):
        self.page.players_state()

    def publish(self):
        """Show the players what the DM's map shows now."""
        first = self.snap is None or self.snap.map_id != self.page.map()["id"] or self.snap.fid != self.page.fid()
        self.snap = Snapshot(self.page, self.eyes)
        self._shown_print = self._print()
        self.pending = False
        self._turn_key = self._turn_now()
        self.page.screen._save()
        if self.window is not None:
            self.window.show_snapshot(self.snap, refit=first)
            if self.follow:
                self._follow()
        if self.snap.twinkles:
            self._twinkle_timer.start()
        self.page.players_state()
        self.page.canvas.update()

    def _print(self):
        """What the players' view is made from, to tell whether anything
        but the turn has changed since it was shown."""
        import json
        st = self.page.screen.state
        m = {k: v for k, v in self.page.map().items() if k != "fog"}
        m["marks"] = [mk for mk in m.get("marks", []) if mk.get("who") == "all"]     # (the DM's own: not theirs)
        order = [{k: v for k, v in e.items() if k != "init"} for e in st["init"]["order"]]
        return json.dumps([m, self.page.fid(), st.get("party"), order, self.eyes], sort_keys=True, default=str)

    def _turn_now(self):
        init = self.page.screen.state["init"]
        return (init.get("round"), init.get("turn"), len(init.get("order", [])))

    def dirty(self):
        """Something on the DM's side changed."""
        if self.snap is None:
            return
        if self._turn_now() != self._turn_key:
            # a new turn shows straight away
            self._turn_key = self._turn_now()
            self.snap.set_turn(self.page)
            if self.window is not None:
                self.window.show_snapshot(self.snap)
                if self.follow:
                    self._follow()
        if self._print() == self._shown_print:
            if self.pending:
                self.pending = False          # (changed, and undone)
                self.page.players_state()
            return
        if self.live and self.is_open():
            self._live_timer.start()
            return
        self.pending = True
        self.page.players_state()

    def _follow(self):
        snap = self.snap
        if snap is None or snap.turn is None or snap.turn[0] != "pc" or self.window is None:
            return
        pc = next((p for p in snap.m["pieces"] if p.get("pc") == snap.turn[1] and p.get("floor") == snap.fid), None)
        if pc is not None:
            self.window.canvas.centre_on(*M.piece_centre(pc))
            if self.three_d and self.window.view3d is not None:
                x, y = M.piece_centre(pc)
                self.window.view3d.glide(x, y)

    def set_3d(self, on):
        self.three_d = bool(on)
        if self.window is not None:
            self.window.set_3d(self.three_d)

    def send_view(self):
        if self.window is None:
            return
        mine, theirs = self.page.view3d if self.page.in_3d() else None, self.window.view3d
        if self.three_d and mine is not None and theirs is not None:
            a = mine.rootObject()
            t = a.property("target")
            theirs.glide(t.x(), t.z(), a.property("dist"), a.property("yaw"), a.property("pitch"))
        else:
            self.window.canvas.copy_view(self.page.canvas)

    def fit_view(self):
        if self.window is not None:
            if self.three_d and self.window.view3d is not None:
                self.window.view3d.fit()
            else:
                self.window.canvas.fit()

    def ping(self, map_id, fid, x, y):
        self.pings.append((map_id, fid, x, y, time.monotonic()))
        self._ping_timer.start()

    def _twinkle(self):
        if self.is_open() and self.snap is not None and self.snap.twinkles:
            self.window.canvas.update()
        else:
            self._twinkle_timer.stop()

    def _tick(self):
        now = time.monotonic()
        self.pings = [pg for pg in self.pings if now - pg[4] < PING_SECONDS]
        if self.window is not None:
            self.window.canvas.update()
        self.page.canvas.update()
        if not self.pings:
            self._ping_timer.stop()
