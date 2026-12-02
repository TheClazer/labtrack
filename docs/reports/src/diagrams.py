"""Vector diagrams for the LabTrack reports, drawn in the style of the templates.
Each public function takes a Cv (top-left coordinates) and draws one figure.
Sizes (W, H) are exported next to each function in SIZES."""
from __future__ import annotations

import math

from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth

from common import GREEN, GRID, HEAD, INK

P_FILL = colors.Color(0.929, 0.961, 0.875)
P_LINE = colors.Color(0.357, 0.549, 0.118)
E_FILL = colors.Color(0.941, 0.941, 0.941)
E_SHADOW = colors.Color(0.788, 0.788, 0.788)
DIA_FILL = colors.Color(1.0, 0.957, 0.839)
PK_FILL = colors.Color(0.953, 0.867, 0.682)
D222 = colors.HexColor("#222222")
FK_COLORS = [colors.Color(0.69, 0.188, 0.376), colors.Color(0.122, 0.478, 0.549), colors.Color(0.18, 0.49, 0.196),
             colors.Color(0.482, 0.247, 0.596), colors.Color(0.761, 0.416, 0.0), colors.Color(0.545, 0.353, 0.169),
             colors.Color(0.227, 0.357, 0.627), colors.Color(0.627, 0.125, 0.125), colors.Color(0.0, 0.475, 0.42),
             colors.Color(0.427, 0.298, 0.255), colors.Color(0.369, 0.208, 0.694), colors.Color(0.71, 0.537, 0.0)]


def sw(s, f="Arial", z=7.2):
    return stringWidth(s, f, z)


# ====================================================================== DFD primitives
class Node:
    def anchor(self, tx, ty):
        raise NotImplementedError


class Proc(Node):
    def __init__(self, x, y, num, lines, r=40):
        self.x, self.y, self.num, self.lines, self.r = x, y, num, lines, r

    def draw(self, cv):
        x, y, r = self.x, self.y, self.r
        cv.circle(x, y, r, stroke=P_LINE, fill=P_FILL, width=2.2)
        ly = y - r * 0.42
        dx = math.sqrt(r * r - (ly - y) ** 2) - 2
        cv.line(x - dx, ly, x + dx, ly, color=P_LINE, width=1.2)
        cv.text(x, ly - 5, self.num, "Arial-Bold", 8.8 if r >= 38 else 8.2, align="c")
        cv.lines(x, y + r * 0.22, self.lines, "Arial", 7.6 if r >= 38 else 7.2, lead=9.5)

    def anchor(self, tx, ty):
        a = math.atan2(ty - self.y, tx - self.x)
        return self.x + self.r * math.cos(a), self.y + self.r * math.sin(a)


class Box(Node):
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    def anchor(self, tx, ty):
        cx, cy = self.cx, self.cy
        dx, dy = tx - cx, ty - cy
        if dx == 0 and dy == 0:
            return cx, cy
        sx = (self.w / 2) / abs(dx) if dx else 1e9
        sy = (self.h / 2) / abs(dy) if dy else 1e9
        s = min(sx, sy)
        return cx + dx * s, cy + dy * s


class Ext(Box):
    def __init__(self, x, y, w, h, lines):
        super().__init__(x, y, w, h)
        self.lines_ = lines

    def draw(self, cv):
        cv.rect(self.x + 2.5, self.y + 2.5, self.w, self.h, stroke=None, fill=E_SHADOW)
        cv.rect(self.x, self.y, self.w, self.h, stroke=colors.HexColor("#333333"), fill=E_FILL, width=1.4)
        cv.lines(self.cx, self.cy, self.lines_, "Arial-Bold", 8.8 if self.h > 50 else 8.0, lead=11)


class Store(Box):
    def __init__(self, x, y, sid, lines, w=136, h=32):
        super().__init__(x, y, w, h)
        self.sid, self.lines_ = sid, lines

    def draw(self, cv):
        x, y, w, h = self.x, self.y, self.w, self.h
        cv.rect(x, y, w, h, stroke=None, fill=colors.white)
        c = colors.HexColor("#333333")
        cv.line(x, y, x + w, y, c, 1.8)
        cv.line(x, y + h, x + w, y + h, c, 1.8)
        cv.line(x, y, x, y + h, c, 1.8)
        cv.line(x + 26, y, x + 26, y + h, c, 1.0)
        cv.text(x + 13, y + h / 2 + 2.6, self.sid, "Arial-Bold", 7.4, align="c")
        cv.lines(x + 26 + (w - 26) / 2, y + h / 2, self.lines_, "Arial-Bold", 7.0, lead=9)


def flow(cv, a, b, label=None, t=0.5, off=-4, pa=None, pb=None, align="c", both=False, via=None, lx=None, ly=None,
         size=7.2):
    """Arrow from node a to node b (anchors computed unless pa/pb given)."""
    pts_mid = via or []
    tgt_a = pts_mid[0] if pts_mid else (pb or (b.cx if isinstance(b, Box) else b.x, b.cy if isinstance(b, Box) else b.y))
    p1 = pa or a.anchor(*tgt_a)
    src_b = pts_mid[-1] if pts_mid else p1
    p2 = pb or b.anchor(*src_b)
    pts = [p1] + pts_mid + [p2]
    cv.arrow(pts, color=colors.HexColor("#333333"), width=1.2, both=both, size=5.2)
    if label:
        if lx is None:
            # label on the longest segment
            segs = list(zip(pts[:-1], pts[1:]))
            (x1, y1), (x2, y2) = max(segs, key=lambda s: math.dist(*s))
            mx, my = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        else:
            mx, my = lx, ly
        items = label if isinstance(label, list) else [label]
        for i, s in enumerate(items):
            cv.text(mx, my + off - (len(items) - 1 - i) * 8.6, s, "Arial", size, align=align)


def hflow(cv, x1, x2, y, label, label_side="l", size=7.2):
    """Straight horizontal arrow from x1 to x2 at y, label above at the start side."""
    cv.arrow([(x1, y), (x2, y)], color=colors.HexColor("#333333"), width=1.35, size=5.2)
    if label_side == "l":
        cv.text(min(x1, x2) + 4, y - 3.5, label, "Arial", size, align="l")
    else:
        cv.text(max(x1, x2) - 4, y - 3.5, label, "Arial", size, align="r")


# ====================================================================== DFD level 0
def dfd_level0(cv):
    cx, cy, r = 387, 140, 112
    users = Ext(0, 2, 92, 122, ["LAB USER"])
    inch = Ext(0, 152, 92, 124, ["LAB", "INCHARGE"])
    tech = Ext(682, 0, 92, 86, ["TECHNICIAN"])
    adm = Ext(682, 100, 92, 86, ["ADMIN-", "ISTRATOR"])
    ven = Ext(682, 200, 92, 76, ["VENDOR"])
    for e in (users, inch, tech, adm, ven):
        e.draw(cv)
    cv.circle(cx, cy, r, stroke=P_LINE, fill=P_FILL, width=2.2)
    cv.line(cx - 100, cy - 50, cx + 100, cy - 50, color=P_LINE, width=1.2)
    cv.text(cx, cy - 64, "0.0", "Arial-Bold", 8.8, align="c")
    cv.lines(cx, cy + 10, ["LabTrack", "System"], "Arial", 7.6, lead=10)

    def edge_x(y, side):
        d = math.sqrt(max(r * r - (y - cy) ** 2, 0))
        return cx - d if side == "l" else cx + d

    left = [(users, 20, True, "Login details; equipment, description, severity, photos"),
            (users, 46, False, "Failure ID, NLP fault type, similar failures"),
            (users, 72, True, "Search filters (lab, category, model, date)"),
            (users, 98, False, "Report status and repair history"),
            (inch, 168, True, "Technician assignment; severity change"),
            (inch, 194, False, "Open reports; warranty and repeat-failure alerts"),
            (inch, 220, True, "Closure remarks; equipment status"),
            (inch, 246, False, "Dashboards: MTBF, MTTR, downtime, cost")]
    for ent, y, into, lab in left:
        x0, x1 = 92, edge_x(y, "l")
        hflow(cv, x0, x1, y, lab) if into else hflow(cv, x1, x0, y, lab)
    right = [(tech, 16, False, "Assigned jobs, failure details"),
             (tech, 42, True, "Repair action, parts used, cost, outcome"),
             (tech, 68, True, "Technician notes, diagnostic logs"),
             (adm, 116, True, "Lab, equipment, vendor, part, user records"),
             (adm, 142, False, "Saved IDs, constraint messages"),
             (adm, 168, False, "Audit trail (Failure_Audit)"),
             (ven, 218, True, "Vendor contact details, service charges"),
             (ven, 244, False, "Jobs of vendor technicians (their login)")]
    for ent, y, into, lab in right:
        x0, x1 = 682, edge_x(y, "r")
        hflow(cv, x0, x1, y, lab, "r") if into else hflow(cv, x1, x0, y, lab, "r")


# ====================================================================== DFD level 1
def dfd_level1(cv):
    user = Ext(0, 30, 80, 150, ["LAB USER"])
    inch = Ext(0, 236, 80, 236, ["LAB", "INCHARGE"])
    tech = Ext(694, 150, 80, 150, ["TECH-", "NICIAN"])
    adm = Ext(694, 330, 80, 74, ["ADMIN-", "ISTRATOR"])
    ven = Ext(694, 420, 80, 52, ["VENDOR"])
    p1 = Proc(180, 92, "1.0", ["Report", "failure"])
    p2 = Proc(400, 44, "2.0", ["NLP classify,", "find similar"])
    p3 = Proc(180, 268, "3.0", ["Assign", "repair"])
    p5 = Proc(180, 366, "5.0", ["Close", "report"])
    p6 = Proc(180, 448, "6.0", ["Analytics", "and alerts"], r=36)
    p4 = Proc(590, 214, "4.0", ["Record repair", "and parts"])
    p7 = Proc(590, 392, "7.0", ["Manage", "records"])
    d3 = Store(326, 116, "D3", ["FAILURE REPORTS", "(Failure_Reports)"], w=150)
    d7 = Store(520, 98, "D7", ["FAILURE NLP", "(MongoDB failure_nlp)"], w=150)
    d4 = Store(326, 196, "D4", ["REPAIRS AND PARTS", "(Repairs, Repair_Parts)"], w=150)
    d8 = Store(500, 280, "D8", ["NOTES, LOGS, PHOTOS", "(MongoDB, GridFS)"], w=150)
    d6 = Store(326, 300, "D6", ["FAILURE AUDIT", "(Failure_Audit)"], w=150)
    d2 = Store(326, 376, "D2", ["LABS, EQUIPMENT", "(Laboratories, Equipment)"], w=150)
    d5 = Store(326, 446, "D5", ["TECHNICIANS, VENDORS,", "SPARE PARTS, USERS"], w=150)
    for n in (user, inch, tech, adm, ven, d3, d7, d4, d8, d6, d2, d5, p1, p2, p3, p5, p6, p4, p7):
        n.draw(cv)
    # lab user <-> 1.0
    flow(cv, user, p1, "Failure details, photos", pa=(80, 72), pb=(p1.x - 40, 72), lx=84, ly=72, align="l")
    flow(cv, p1, user, "Failure ID, similar faults", pa=(p1.x - 39, 104), pb=(80, 104), lx=84, ly=104, align="l")
    flow(cv, user, d3, "Search filters", pa=(80, 150), pb=(326, 150), lx=84, ly=150, align="l", via=None)
    flow(cv, d3, user, "Status, repair history", pa=(326, 142), pb=(80, 162), lx=84, ly=170, align="l", off=6)
    # 1.0 <-> 2.0 / stores
    flow(cv, p1, p2, "Description", lx=270, ly=56, align="c")
    flow(cv, p2, p1, "Components, symptoms, type", pa=p2.anchor(p1.x, p1.y + 20), pb=p1.anchor(p2.x, p2.y + 30), lx=300, ly=96, off=0)
    flow(cv, p1, d3, "New report (sp_report_failure)", pa=p1.anchor(326, 132), pb=(326, 128), lx=262, ly=120, off=-2)
    flow(cv, p2, d7, "NLP tags", pb=(560, 98), lx=505, ly=74)
    flow(cv, d7, p2, None, pa=(530, 98), pb=p2.anchor(520, 110))
    cv.text(470, 92, "Earlier tags", "Arial", 7.2, align="c")
    # 3.0 assign
    flow(cv, inch, p3, "Technician choice", pa=(80, 258), pb=(p3.x - 40, 258), lx=84, ly=258, align="l")
    flow(cv, p3, inch, "Open reports", pa=(p3.x - 39, 280), pb=(80, 280), lx=84, ly=280, align="l")
    flow(cv, p3, d4, "New repair row", pa=p3.anchor(326, 220), pb=(326, 220), lx=262, ly=228, off=-2)
    flow(cv, d5, p3, None, pa=(352, 446), pb=p3.anchor(300, 330))
    cv.text(262, 318, "Technicians", "Arial", 7.2, align="c")
    # 4.0 technician
    flow(cv, tech, p4, "Action, parts, cost, outcome", pa=(694, 196), pb=p4.anchor(694, 196), lx=690, ly=196, align="r")
    flow(cv, p4, tech, "Assigned jobs", pa=p4.anchor(694, 232), pb=(694, 232), lx=690, ly=232, align="r")
    flow(cv, tech, d8, "Notes, diagnostic logs", pa=(694, 290), pb=(650, 290), lx=690, ly=284, align="r")
    flow(cv, p4, d4, "Completion, part lines", pa=p4.anchor(476, 212), pb=(476, 212), lx=512, ly=204)
    flow(cv, p4, d8, None, pa=p4.anchor(590, 280), pb=(590, 280))
    cv.text(596, 272, "Completion note", "Arial", 7.2, align="l")
    # triggers -> audit and status
    flow(cv, d4, d6, "Triggers: audit rows", pa=(400, 228), pb=(400, 300), lx=404, ly=268, align="l", off=0)
    flow(cv, d4, d3, "Report status", pa=(440, 196), pb=(440, 148), lx=444, ly=176, align="l", off=0)
    flow(cv, d3, d2, None, pa=(340, 148), pb=(340, 376))
    cv.text(336, 352, "Equipment status (triggers)", "Arial", 7.2, align="r")
    # 5.0 close
    flow(cv, inch, p5, "Closure remarks", pa=(80, 356), pb=(p5.x - 40, 356), lx=84, ly=356, align="l")
    flow(cv, p5, d3, "closed", pa=p5.anchor(380, 148), pb=(380, 148), lx=300, ly=262, off=0, align="c")
    # 6.0 analytics
    flow(cv, p6, inch, "Dashboards, alerts", pa=(p6.x - 36, 452), pb=(80, 452), lx=84, ly=452, align="l")
    flow(cv, d2, p6, "Warranty, health", pa=(326, 400), pb=p6.anchor(326, 420), lx=272, ly=416, off=-3)
    flow(cv, d4, p6, None, pa=(326, 222), pb=p6.anchor(300, 300), via=[(300, 222), (300, 420)])
    cv.text(296, 252, "MTBF, MTTR", "Arial", 7.2, align="r")
    # 7.0 admin & vendor
    flow(cv, adm, p7, "Records", pa=(694, 360), pb=p7.anchor(694, 360), lx=690, ly=356, align="r")
    flow(cv, p7, adm, "IDs, errors", pa=p7.anchor(694, 384), pb=(694, 384), lx=690, ly=394, align="r", off=6)
    flow(cv, ven, p7, "Vendor details", pa=(694, 446), pb=p7.anchor(694, 446), lx=690, ly=442, align="r")
    flow(cv, p7, d2, "Labs, equipment", pa=p7.anchor(476, 392), pb=(476, 392), lx=512, ly=388)
    flow(cv, p7, d5, "Users, technicians, vendors, parts", pa=p7.anchor(476, 456), pb=(476, 462), lx=530, ly=470, off=4)


# ====================================================================== DFD level 2
def _row_flow(cv, a, b, label, y=None):
    y = y if y is not None else a.y
    flow(cv, a, b, label, pa=(a.x + a.r, y), pb=(b.x - b.r, y), lx=(a.x + a.r + b.x - b.r) / 2, ly=y)


def dfd_l2_report(cv):
    """Level 2 of 1.0 Report failure (W=774, H=190)."""
    u = Ext(0, 10, 80, 108, ["LAB USER"])
    y = 64
    p = [Proc(180, y, "1.1", ["Validate", "form, photos"], 36), Proc(318, y, "1.2", ["Classify", "fault type"], 36),
         Proc(456, y, "1.3", ["Insert via", "sp_report_", "failure"], 36), Proc(594, y, "1.4", ["Audit, set", "equipment", "status"], 36),
         Proc(720, 150, "1.5", ["Store tags,", "photos"], 32)]
    d3 = Store(396, 150, "D3", ["FAILURE REPORTS"], w=120, h=26)
    d6 = Store(560, 150, "D6", ["FAILURE AUDIT"], w=110, h=26)
    d2 = Store(640, 8, "D2", ["EQUIPMENT"], w=110, h=26)
    d7 = Store(560, 0, "D7", [""], w=0, h=0)  # placeholder (not drawn)
    for n in (u, d3, d6, d2, *p):
        n.draw(cv)
    flow(cv, u, p[0], "Equipment, description, severity", pa=(80, 52), pb=(p[0].x - 35, 52), lx=84, ly=52, align="l")
    flow(cv, p[0], u, "Field errors (422, 413)", pa=(p[0].x - 35, 76), pb=(80, 76), lx=84, ly=76, align="l")
    _row_flow(cv, p[0], p[1], "Valid input")
    _row_flow(cv, p[1], p[2], "Type (auto or chosen)")
    _row_flow(cv, p[2], p[3], "New failure_id")
    flow(cv, p[2], d3, "INSERT; trigger checks", pa=(456, 100), pb=(456, 150), lx=460, ly=128, align="l", off=0)
    flow(cv, p[3], d6, "'reported' row", pa=(600, 100), pb=(600, 150), lx=604, ly=128, align="l", off=0)
    flow(cv, p[3], d2, "critical -> out_of_service", pa=p[3].anchor(660, 34), pb=(660, 34), lx=650, ly=46, align="l", off=0)
    flow(cv, p[3], p[4], None, pa=p[3].anchor(720, 130), pb=p[4].anchor(594, 100))
    cv.text(690, 106, "failure_id", "Arial", 7.2, align="l")
    cv.text(720, 188, "to D7, D8 (MongoDB)", "Arial", 7.0, align="c")
    flow(cv, p[3], u, "Failure ID, similar failures", pa=(p[3].x, y - 36), pb=(40, 10), via=[(p[3].x, 4), (40, 4)], lx=330, ly=4, off=-3)


def dfd_l2_nlp(cv):
    """Level 2 of 2.0 NLP classify (W=774, H=180)."""
    src = Ext(0, 20, 86, 90, ["1.0 / 4.0", "(text in)"])
    y = 64
    p = [Proc(180, y, "2.1", ["Tokenise", "(spaCy en)"], 36), Proc(318, y, "2.2", ["EntityRuler:", "COMPONENT,", "SYMPTOM"], 36),
         Proc(456, y, "2.3", ["Weighted", "category", "score"], 36), Proc(594, y, "2.4", ["Jaccard", "similarity"], 36)]
    d3 = Store(520, 140, "D3", ["FAILURE REPORTS"], w=122, h=26)
    d7 = Store(660, 140, "D7", ["FAILURE NLP"], w=110, h=26)
    for n in (src, d3, d7, *p):
        n.draw(cv)
    flow(cv, src, p[0], "Description or note", pa=(86, 64), pb=(p[0].x - 36, 64), lx=90, ly=64, align="l")
    _row_flow(cv, p[0], p[1], "Tokens")
    _row_flow(cv, p[1], p[2], "Components, symptoms")
    _row_flow(cv, p[2], p[3], "fault_category, confidence")
    flow(cv, d3, p[3], "Same equipment / model", pa=(560, 140), pb=p[3].anchor(560, 140), lx=556, ly=122, align="r", off=0)
    flow(cv, d7, p[3], "Stored tags", pa=(690, 140), pb=p[3].anchor(690, 140), lx=670, ly=118, align="l", off=0)
    flow(cv, p[3], src, None, pa=(p[3].x + 36, y), pb=(774, y))
    cv.text(770, y - 4, "Tags + up to 8 similar failures (score >= 0.4)", "Arial", 7.2, align="r")


def dfd_l2_assign(cv):
    """Level 2 of 3.0 Assign repair (W=774, H=180)."""
    u = Ext(0, 10, 80, 108, ["LAB", "INCHARGE"])
    y = 64
    p = [Proc(180, y, "3.1", ["Check role", "and lab"], 36), Proc(330, y, "3.2", ["Call sp_", "assign_", "failure"], 36),
         Proc(480, y, "3.3", ["Check no", "active", "repair"], 36), Proc(630, y, "3.4", ["Set statuses,", "write audit"], 36)]
    d2 = Store(250, 140, "D2", ["LABS, EQUIPMENT"], w=126, h=26)
    d4 = Store(420, 140, "D4", ["REPAIRS"], w=110, h=26)
    d3 = Store(560, 140, "D3", ["FAILURE REPORTS"], w=120, h=26)
    d6 = Store(690, 140, "D6", ["AUDIT"], w=84, h=26)
    for n in (u, d2, d4, d3, d6, *p):
        n.draw(cv)
    flow(cv, u, p[0], "failure_id, technician_id", pa=(80, 52), pb=(p[0].x - 35, 52), lx=84, ly=52, align="l")
    flow(cv, p[0], u, "403 / trigger message", pa=(p[0].x - 35, 76), pb=(80, 76), lx=84, ly=76, align="l")
    flow(cv, d2, p[0], "incharge_id", pa=(270, 140), pb=p[0].anchor(270, 140), lx=230, ly=118, align="r", off=0)
    _row_flow(cv, p[0], p[1], "Allowed request")
    _row_flow(cv, p[1], p[2], "INSERT Repairs")
    _row_flow(cv, p[2], p[3], "Repair row")
    flow(cv, p[2], d4, "trg_repair_before_insert", pa=(480, 100), pb=(480, 140), lx=484, ly=122, align="l", off=0)
    flow(cv, p[3], d3, "'assigned'", pa=p[3].anchor(620, 140), pb=(620, 140), lx=596, ly=122, align="r", off=0)
    flow(cv, p[3], d6, "audit row", pa=p[3].anchor(720, 140), pb=(720, 140), lx=700, ly=116, align="l", off=0)
    flow(cv, p[3], u, "repair_id; equipment 'under_repair'", pa=(p[3].x, y - 36), pb=(40, 10), via=[(p[3].x, 4), (40, 4)], lx=330, ly=4, off=-3)


def dfd_l2_record(cv):
    """Level 2 of 4.0 Record repair and parts (W=774, H=190)."""
    u = Ext(0, 10, 80, 108, ["TECH-", "NICIAN"])
    y = 64
    p = [Proc(180, y, "4.1", ["Check owner", "of repair"], 36), Proc(316, y, "4.2", ["Validate", "outcome,", "cost, parts"], 36),
         Proc(452, y, "4.3", ["Insert", "Repair_Parts"], 36), Proc(588, y, "4.4", ["sp_complete_", "repair"], 36),
         Proc(718, 150, "4.5", ["Save note", "(MongoDB)"], 32)]
    d5 = Store(150, 140, "D5", ["TECHNICIANS"], w=110, h=26)
    d4 = Store(400, 140, "D4", ["REPAIRS, PARTS"], w=118, h=26)
    d3 = Store(540, 150, "D3", ["REPORTS, AUDIT"], w=116, h=26)
    for n in (u, d5, d4, d3, *p):
        n.draw(cv)
    flow(cv, u, p[0], "Outcome, action, cost, parts", pa=(80, 52), pb=(p[0].x - 35, 52), lx=84, ly=52, align="l")
    flow(cv, p[0], u, "403 / 422 / 409", pa=(p[0].x - 35, 76), pb=(80, 76), lx=84, ly=76, align="l")
    flow(cv, d5, p[0], "user_id link", pa=(190, 140), pb=p[0].anchor(190, 140), lx=196, ly=124, align="l", off=0)
    _row_flow(cv, p[0], p[1], "Own repair")
    _row_flow(cv, p[1], p[2], "Valid lines")
    _row_flow(cv, p[2], p[3], "Flushed lines")
    flow(cv, p[2], d4, "quantity_used", pa=(452, 100), pb=(452, 140), lx=456, ly=122, align="l", off=0)
    flow(cv, p[3], d3, "Triggers: resolved, audit", pa=(588, 100), pb=(588, 150), lx=592, ly=128, align="l", off=0)
    flow(cv, p[3], p[4], None, pa=p[3].anchor(718, 130), pb=p[4].anchor(588, 100))
    cv.text(660, 104, "action text", "Arial", 7.2, align="l")
    flow(cv, p[3], u, "Saved; equipment 'working' or 'out_of_service'", pa=(p[3].x, y - 36), pb=(40, 10), via=[(p[3].x, 4), (40, 4)], lx=330, ly=4, off=-3)


# ====================================================================== ER diagram (Chen)
class ChenEnt:
    def __init__(self, x, y, name, w=None, ext=False):
        self.name = name
        self.w = w or max(78, sw(name, "Arial-Bold", 7.4) + 20)
        self.h = 26
        self.x, self.y, self.ext = x, y, ext

    def draw(self, cv):
        dash = (3, 2) if self.ext else None
        cv.rect(self.x - self.w / 2, self.y - self.h / 2, self.w, self.h, stroke=GREEN if not self.ext else colors.HexColor("#777777"),
                fill=HEAD if not self.ext else colors.white, width=1.2, dash=dash)
        lines = self.name.split("\n")
        cv.lines(self.x, self.y, lines, "Arial-Bold", 7.2, color=GREEN if not self.ext else colors.HexColor("#555555"), lead=8.5)

    def edge(self, tx, ty):
        b = Box(self.x - self.w / 2, self.y - self.h / 2, self.w, self.h)
        return b.anchor(tx, ty)


def chen_rel(cv, x, y, name, w=None, h=24, ext=False):
    w = w or max(60, sw(name, "Arial", 6.4) + 26)
    cv.poly([(x, y - h / 2), (x + w / 2, y), (x, y + h / 2), (x - w / 2, y)], color=D222 if not ext else colors.HexColor("#777777"),
            width=0.9, fill=DIA_FILL if not ext else colors.white, close=True, dash=(3, 2) if ext else None)
    cv.text(x, y + 2.3, name, "Arial", 6.4, color=D222, align="c")
    return (x, y, w, h)


def chen_attr(cv, ent, x, y, name, pk=False, derived=False, ext=False):
    rx = sw(name, "Arial", 6.1) / 2 + 6
    ex, ey = (ent[0], ent[1]) if isinstance(ent, tuple) else ent.edge(x, y)
    if not isinstance(ent, tuple):
        ex, ey = ent.edge(x, y)
    a = math.atan2(ey - y, ex - x)
    # point on ellipse toward entity
    px = x + rx * math.cos(a)
    py = y + 8 * math.sin(a)
    cv.line(px, py, ex, ey, color=D222, width=0.55)
    col = colors.HexColor("#2a5db0") if ext else D222
    cv.ellipse(x, y, rx, 8, stroke=col, fill=colors.white, width=0.6, dash=(2, 1.5) if (derived or ext) else None)
    cv.text(x, y + 2.2, name, "Arial", 6.1, color=col, align="c")
    if pk:
        w = sw(name, "Arial", 6.1)
        cv.line(x - w / 2, y + 3.4, x + w / 2, y + 3.4, color=D222, width=0.5)


def chen_link(cv, ent, rel, card, total=False, card_pos=0.25, coff=(6, -4)):
    rx, ry, rw, rh = rel
    ex, ey = ent.edge(rx, ry)
    # diamond boundary point toward entity
    dx, dy = ex - rx, ey - ry
    s = 1 / (abs(dx) / (rw / 2) + abs(dy) / (rh / 2)) if (dx or dy) else 0
    px, py = rx + dx * s, ry + dy * s
    if total:
        nx, ny = -(ey - py), ex - px
        L = math.hypot(nx, ny) or 1
        nx, ny = nx / L * 1.6, ny / L * 1.6
        cv.line(px + nx, py + ny, ex + nx, ey + ny, color=D222, width=0.8)
        cv.line(px - nx, py - ny, ex - nx, ey - ny, color=D222, width=0.8)
    else:
        cv.line(px, py, ex, ey, color=D222, width=0.9)
    cx, cy = ex + (px - ex) * card_pos, ey + (py - ey) * card_pos
    cv.text(cx + coff[0], cy + coff[1], card, "Arial-Bold", 7.0, color=GREEN, align="c")


def er_diagram(cv):
    """Chen ER diagram of LabTrack (W=774, H=470), as in the team SRS; extensions dashed."""
    U = ChenEnt(387, 46, "USER")
    L = ChenEnt(130, 190, "LABORATORY")
    E = ChenEnt(387, 190, "EQUIPMENT")
    F = ChenEnt(640, 190, "FAILURE\nREPORT")
    V = ChenEnt(110, 340, "VENDOR")
    T = ChenEnt(360, 340, "TECHNICIAN")
    R = ChenEnt(640, 340, "REPAIR")
    S = ChenEnt(640, 448, "SPARE PART")
    A = ChenEnt(752 - 30, 270, "FAILURE_\nAUDIT", w=66, ext=True)
    rels = {
        "MANAGES": chen_rel(cv, 200, 110, "MANAGES"),
        "REPORTS": chen_rel(cv, 600, 110, "REPORTS"),
        "HAS": chen_rel(cv, 258, 190, "HAS"),
        "EXPERIENCES": chen_rel(cv, 518, 190, "EXPERIENCES"),
        "RESOLVED_BY": chen_rel(cv, 640, 266, "RESOLVED_BY"),
        "EMPLOYS": chen_rel(cv, 234, 340, "EMPLOYS"),
        "PERFORMS": chen_rel(cv, 505, 340, "PERFORMS"),
        "USES": chen_rel(cv, 560, 410, "USES", w=50),
        "LOGS": chen_rel(cv, 722, 222, "LOGS", w=46, ext=True),
    }
    # attributes
    for nm, x, y, pk in (("user_id", 250, 14, True), ("name", 316, 10, False), ("email", 387, 8, False),
                         ("department", 460, 10, False), ("role", 530, 14, False)):
        chen_attr(cv, U, x, y, nm, pk)
    chen_attr(cv, U, 300, 56, "password_hash", ext=True)
    for nm, x, y, pk in (("lab_id", 40, 140, True), ("lab_name", 34, 166, False), ("department", 34, 192, False),
                         ("building", 36, 218, False), ("room_number", 70, 240, False), ("incharge_id", 150, 236, False)):
        if nm == "incharge_id":
            continue
        chen_attr(cv, L, x, y, nm, pk)
    for nm, x, y, pk in (("equipment_id", 292, 146, True), ("equipment_name", 362, 140, False), ("category", 436, 146, False),
                         ("manufacturer", 488, 152, False), ("model_number", 300, 236, False), ("serial_number", 362, 244, False),
                         ("purchase_date", 430, 240, False), ("warranty_expiry", 500, 232, False), ("equipment_status", 446, 266, False)):
        chen_attr(cv, E, x, y, nm, pk)
    for nm, x, y, pk in (("failure_id", 700, 128, True), ("reported_date", 742, 150, False), ("failure_type", 742, 172, False),
                         ("severity", 744, 194, False), ("description", 690, 238, False), ("report_status", 584, 236, False)):
        chen_attr(cv, F, x, y, nm, pk)
    for nm, x, y, pk in (("vendor_id", 40, 300, True), ("vendor_name", 110, 296, False), ("contact_email", 180, 300, False),
                         ("contact_number", 52, 384, False), ("address", 140, 386, False)):
        chen_attr(cv, V, x, y, nm, pk)
    for nm, x, y, pk in (("technician_id", 300, 392, True), ("name", 356, 396, False), ("specialization", 420, 386, False),
                         ("contact_number", 300, 412, False), ("technician_type", 390, 418, False)):
        chen_attr(cv, T, x, y, nm, pk)
    for nm, x, y, pk, dv in (("repair_id", 716, 312, True, False), ("start_date", 740, 336, False, False),
                             ("completion_date", 734, 362, False, False), ("action_taken", 720, 386, False, False),
                             ("repair_cost", 574, 300, False, False), ("repair_outcome", 560, 278, False, False),
                             ("downtime_days", 566, 366, False, True)):
        chen_attr(cv, R, x, y, nm, pk, derived=dv)
    for nm, x, y, pk in (("part_id", 720, 432, True), ("part_name", 730, 456, False), ("part_number", 590, 466, False),
                         ("unit_cost", 700, 466, False)):
        chen_attr(cv, S, x, y, nm, pk)
    chen_attr(cv, rels["USES"][:2], 500, 432, "quantity_used")
    # links
    chen_link(cv, U, rels["MANAGES"], "1", card_pos=0.3, coff=(-6, -2))
    chen_link(cv, L, rels["MANAGES"], "N", card_pos=0.3, coff=(-8, 0))
    chen_link(cv, U, rels["REPORTS"], "1", card_pos=0.3, coff=(6, -2))
    chen_link(cv, F, rels["REPORTS"], "N", total=True, card_pos=0.3, coff=(8, 0))
    chen_link(cv, L, rels["HAS"], "1", coff=(0, -5))
    chen_link(cv, E, rels["HAS"], "N", total=True, coff=(0, -5))
    chen_link(cv, E, rels["EXPERIENCES"], "1", coff=(0, -5))
    chen_link(cv, F, rels["EXPERIENCES"], "N", total=True, coff=(0, -5))
    chen_link(cv, F, rels["RESOLVED_BY"], "1", coff=(-7, 2))
    chen_link(cv, R, rels["RESOLVED_BY"], "N", total=True, coff=(-7, 2))
    chen_link(cv, V, rels["EMPLOYS"], "1", coff=(0, -5))
    chen_link(cv, T, rels["EMPLOYS"], "N", coff=(0, -5))
    chen_link(cv, T, rels["PERFORMS"], "1", coff=(0, -5))
    chen_link(cv, R, rels["PERFORMS"], "N", total=True, coff=(0, -5))
    chen_link(cv, R, rels["USES"], "M", coff=(-8, 0))
    chen_link(cv, S, rels["USES"], "N", coff=(-8, -2))
    for ent, rel in ((F, "LOGS"), (A, "LOGS")):
        rx, ry, rw, rh = rels[rel]
        ex, ey = ent.edge(rx, ry)
        cv.line(rx, ry, ex, ey, color=colors.HexColor("#777777"), width=0.8, dash=(3, 2))
    cv.text(714, 206, "1", "Arial-Bold", 7, GREEN, "c")
    cv.text(730, 246, "N", "Arial-Bold", 7, GREEN, "c")
    for e in (U, L, E, F, V, T, R, S, A):
        e.draw(cv)


# ====================================================================== relational schema (row style)
REL = [
    ("USERS", ["user_id", "name", "email", "department", "role", "password_hash", "created_at"], ["user_id"], ["email"]),
    ("LABORATORIES", ["lab_id", "lab_name", "department", "building", "room_number", "incharge_id"], ["lab_id"], ["lab_name", "building", "room_number"]),
    ("EQUIPMENT", ["equipment_id", "lab_id", "equipment_name", "category", "manufacturer", "model_number", "serial_number",
                   "purchase_date", "warranty_expiry", "equipment_status"], ["equipment_id"], ["serial_number"]),
    ("FAILURE_REPORTS", ["failure_id", "equipment_id", "reported_by", "reported_date", "failure_type", "description", "severity",
                         "report_status"], ["failure_id"], []),
    ("VENDORS", ["vendor_id", "vendor_name", "contact_email", "contact_number", "address"], ["vendor_id"], ["vendor_name"]),
    ("TECHNICIANS", ["technician_id", "name", "specialization", "contact_number", "technician_type", "vendor_id", "user_id"],
     ["technician_id"], ["user_id"]),
    ("REPAIRS", ["repair_id", "failure_id", "technician_id", "start_date", "completion_date", "action_taken", "repair_cost",
                 "repair_outcome"], ["repair_id"], []),
    ("SPARE_PARTS", ["part_id", "part_name", "part_number", "unit_cost"], ["part_id"], ["part_number"]),
    ("REPAIR_PARTS", ["repair_id", "part_id", "quantity_used"], ["repair_id", "part_id"], []),
    ("FAILURE_AUDIT", ["audit_id", "failure_id", "action", "old_value", "new_value", "performed_by", "performed_at", "remarks"],
     ["audit_id"], []),
]
FKS = [("LABORATORIES", "incharge_id", "USERS"), ("EQUIPMENT", "lab_id", "LABORATORIES"),
       ("FAILURE_REPORTS", "equipment_id", "EQUIPMENT"), ("FAILURE_REPORTS", "reported_by", "USERS"),
       ("TECHNICIANS", "vendor_id", "VENDORS"), ("TECHNICIANS", "user_id", "USERS"),
       ("REPAIRS", "failure_id", "FAILURE_REPORTS"), ("REPAIRS", "technician_id", "TECHNICIANS"),
       ("REPAIR_PARTS", "repair_id", "REPAIRS"), ("REPAIR_PARTS", "part_id", "SPARE_PARTS"),
       ("FAILURE_AUDIT", "failure_id", "FAILURE_REPORTS"), ("FAILURE_AUDIT", "performed_by", "USERS")]
EXT_ATTRS = {("USERS", "password_hash"), ("USERS", "created_at"), ("TECHNICIANS", "user_id")}


def rel_schema_rows(cv, x0=150, y0=58, gap=38.5, chan_x0=700, chan_step=7.5, fs=7.2):
    """Draw REL as rows of cells with FK arrows; returns bottom y."""
    cells = {}
    rowy = {}
    ch = 15.3
    for i, (name, attrs, pk, ck) in enumerate(REL):
        y = y0 + i * gap
        rowy[name] = y
        cv.text(x0 - 6, y + 10.5, name, "Arial-Bold", 7.7, color=D222, align="r")
        x = x0
        for a in attrs:
            w = sw(a, "Arial", fs) + 9
            ispk = a in pk
            cv.rect(x, y, w, ch, stroke=D222, fill=PK_FILL if ispk else colors.white, width=0.8)
            col = colors.HexColor("#2a5db0") if (name, a) in EXT_ATTRS else D222
            cv.text(x + 4.5, y + 10.6, a, "Arial", fs, color=col)
            tw = sw(a, "Arial", fs)
            if ispk:
                cv.line(x + 4.5, y + 12.4, x + 4.5 + tw, y + 12.4, color=D222, width=0.6)
            elif a in ck:
                cv.line(x + 4.5, y + 12.4, x + 4.5 + tw, y + 12.4, color=D222, width=0.6, dash=(1.4, 1.4))
            cells[(name, a)] = (x, y, w)
            x += w
    incoming = {}
    outgoing = {}
    for k, (src, col, tgt) in enumerate(FKS):
        color = FK_COLORS[k % len(FK_COLORS)]
        sx, sy, sw_ = cells[(src, col)]
        tpk = next(a for a in dict((r[0], r) for r in REL)[tgt][2:3][0])
        tx, ty, tw_ = cells[(tgt, tpk)]
        i_in = incoming.get(tgt, 0)
        incoming[tgt] = i_in + 1
        j_out = outgoing.get(src, 0)
        outgoing[src] = j_out + 1
        chan = chan_x0 + k * chan_step
        exit_x = sx + sw_ / 2 + j_out * 3
        exit_y = sy - 3.2 - j_out * 3.4
        entry_x = tx + 5 + i_in * 5.2
        entry_y = ty + ch + 3.2 + i_in * 3.4
        cv.arrow([(exit_x, sy), (exit_x, exit_y), (chan, exit_y), (chan, entry_y), (entry_x, entry_y), (entry_x, ty + ch)],
                 color=color, width=1.0, size=4.6)
    return y0 + len(REL) * gap


def relational_page(cv):
    """Whole landscape relational-schema page body (W=842, H=595) - used for the 1-page document."""
    cv.text(421, 22, f"RV College of Engineering®, Bengaluru – 59  |  Department of Information Science and Engineering  |  DBMS (CD252IA)",
            "Arial-Bold", 8.5, colors.black, "c")
    cv.text(14, 46, "Relational Schema: LabTrack", "Arial-Bold", 13.2, D222)
    cv.text(14, 62, "10 relations of the 3NF database (database/01_schema.sql), MySQL 8.4 InnoDB; MongoDB collections are not drawn",
            "Arial", 7.7, D222)
    # legend
    cv.rect(573.5, 30, 254.4, 40, stroke=colors.HexColor("#999999"), fill=colors.white, width=0.6)
    cv.rect(579.7, 34, 22.3, 8.2, stroke=D222, fill=PK_FILL, width=0.8)
    cv.line(582.7, 40.2, 599, 40.2, D222, 0.7)
    cv.text(608, 41, "Primary key (underlined, shaded)", "Arial", 6.7, D222)
    cv.rect(579.7, 45.4, 22.3, 8.2, stroke=D222, fill=colors.white, width=0.8)
    cv.line(582.7, 51.4, 599, 51.4, D222, 0.7, dash=(1.5, 1.5))
    cv.text(608, 52.2, "Candidate key (UNIQUE, dashed underline)", "Arial", 6.7, D222)
    cv.arrow([(579.7, 63.5), (602, 63.5)], color=FK_COLORS[1], width=1.1, size=4.6)
    cv.text(608, 64.4, "Foreign key: arrow from FK to the referenced PK", "Arial", 6.7, D222)
    bottom = rel_schema_rows(cv, x0=146, y0=84, gap=42.6, chan_x0=716, chan_step=8.6)
    y = bottom + 8
    notes = [
        "Candidate keys: USERS email; LABORATORIES lab_name and (building, room_number); EQUIPMENT serial_number; VENDORS vendor_name; "
        "TECHNICIANS user_id; SPARE_PARTS part_number.",
        "Blue attribute names are implementation extensions beyond the SRS (password_hash, created_at, Technicians.user_id); FAILURE_AUDIT is "
        "filled only by triggers. downtime_days is derived (fn_downtime_days) and not stored.",
        "Views (not drawn): v_repair_details, v_failure_details, v_equipment_overview, v_lab_health and 8 more.  Routines: 4 functions, 9 procedures, "
        "9 triggers (02_routines.sql).",
        "MongoDB (not drawn): failure_nlp, technician_notes, diagnostic_logs and GridFS photos carry failure_id / equipment_id that refer to "
        "FAILURE_REPORTS and EQUIPMENT.",
    ]
    for i, n in enumerate(notes):
        cv.text(14, y + i * 10.5, n, "Arial", 6.5, D222)
    cv.text(421, y + len(notes) * 10.5 + 16,
            "Figure 1: Relational schema of LabTrack after normalization (3NF / BCNF)   |   Harsha Nyamagouda (1RV24IS044), Ishan Aditya (1RV24IS050)",
            "Arial-BoldItalic", 9.8, colors.black, "c")


# ====================================================================== relational schema (box style, SRS p4)
BOX_POS = {  # name: (x, y, width) top-left
    "Laboratories": (0, 0, 140), "Equipment": (0, 110, 140), "Failure_Audit": (0, 255, 140),
    "Users": (158, 0, 140), "Failure_Reports": (158, 140, 140),
    "Technicians": (316, 0, 140), "Repairs": (316, 140, 140),
    "Vendors": (474, 0, 140), "Repair_Parts": (474, 140, 140), "Spare_Parts": (632, 140, 140),
}
BOX_ATTRS = {
    "Users": [("PK", "user_id"), ("", "name"), ("", "email"), ("", "department"), ("", "role"), ("", "password_hash"), ("", "created_at")],
    "Laboratories": [("PK", "lab_id"), ("", "lab_name"), ("", "department"), ("", "building"), ("", "room_number"), ("FK", "incharge_id")],
    "Equipment": [("PK", "equipment_id"), ("FK", "lab_id"), ("", "equipment_name"), ("", "category"), ("", "manufacturer"),
                  ("", "model_number"), ("", "serial_number"), ("", "purchase_date"), ("", "warranty_expiry"), ("", "equipment_status")],
    "Failure_Reports": [("PK", "failure_id"), ("FK", "equipment_id"), ("FK", "reported_by"), ("", "reported_date"), ("", "failure_type"),
                        ("", "description"), ("", "severity"), ("", "report_status")],
    "Vendors": [("PK", "vendor_id"), ("", "vendor_name"), ("", "contact_email"), ("", "contact_number"), ("", "address")],
    "Technicians": [("PK", "technician_id"), ("", "name"), ("", "specialization"), ("", "contact_number"), ("", "technician_type"),
                    ("FK", "vendor_id"), ("FK", "user_id")],
    "Repairs": [("PK", "repair_id"), ("FK", "failure_id"), ("FK", "technician_id"), ("", "start_date"), ("", "completion_date"),
                ("", "action_taken"), ("", "repair_cost"), ("", "repair_outcome")],
    "Spare_Parts": [("PK", "part_id"), ("", "part_name"), ("", "part_number"), ("", "unit_cost")],
    "Repair_Parts": [("PK,FK", "repair_id"), ("PK,FK", "part_id"), ("", "quantity_used")],
    "Failure_Audit": [("PK", "audit_id"), ("FK", "failure_id"), ("", "action"), ("", "old_value"), ("", "new_value"),
                      ("FK", "performed_by"), ("", "performed_at"), ("", "remarks")],
}


def _box_geom(name):
    x, y, w = BOX_POS[name]
    h = 14 + len(BOX_ATTRS[name]) * 9.6 + 5
    return x, y, w, h


def rel_schema_boxes(cv):
    """Box-style relational schema (W=774, H=360)."""
    for name, attrs in BOX_ATTRS.items():
        x, y, w, h = _box_geom(name)
        cv.rect(x, y, w, h, stroke=GREEN, fill=colors.white, width=1.1)
        cv.rect(x, y, w, 13, stroke=GREEN, fill=HEAD, width=1.1)
        cv.text(x + w / 2, y + 9.4, name, "Arial-Bold", 6.8, GREEN, "c")
        for i, (k, a) in enumerate(attrs):
            yy = y + 23 + i * 9.6
            cv.text(x + 4, yy, k, "Arial-Bold", 5.0, GREEN)
            ext = (name.upper(), a) in EXT_ATTRS or name == "Failure_Audit"
            f = "Arial-Bold" if "PK" in k else ("Arial-Italic" if k == "FK" else "Arial")
            cv.text(x + 30, yy, a, f, 6.1, colors.HexColor("#2a5db0") if ext and name != "Failure_Audit" else D222)
    def side(name, tx, ty):
        x, y, w, h = _box_geom(name)
        return Box(x, y, w, h).anchor(tx, ty)
    arrows = [("Laboratories", "incharge_id", "Users"), ("Equipment", "lab_id", "Laboratories"),
              ("Failure_Reports", "equipment_id", "Equipment"), ("Failure_Reports", "reported_by", "Users"),
              ("Technicians", "vendor_id", "Vendors"), ("Technicians", "user_id", "Users"),
              ("Repairs", "failure_id", "Failure_Reports"), ("Repairs", "technician_id", "Technicians"),
              ("Repair_Parts", "repair_id", "Repairs"), ("Repair_Parts", "part_id", "Spare_Parts"),
              ("Failure_Audit", "failure_id", "Failure_Reports"), ("Failure_Audit", "performed_by", "Users")]
    for src, col, tgt in arrows:
        sx, sy, swd, sh = _box_geom(src)
        tx, ty, tw, th = _box_geom(tgt)
        i = [a for _, a in BOX_ATTRS[src]].index(col)
        ay = sy + 23 + i * 9.6 - 2.5
        # leave from the side facing the target, at the FK attribute row
        if tx + tw <= sx:
            p1 = (sx, ay)
            p2 = (tx + tw, min(max(ay, ty + 8), ty + th - 4))
        elif tx >= sx + swd:
            p1 = (sx + swd, ay)
            p2 = (tx, min(max(ay, ty + 8), ty + th - 4))
        else:
            p1 = (sx + swd / 2, sy) if ty < sy else (sx + swd / 2, sy + sh)
            p2 = (tx + tw / 2, ty + th) if ty < sy else (tx + tw / 2, ty)
        cv.arrow([p1, p2], color=colors.HexColor("#222222"), width=0.8, size=4.4)
    cv.text(0, 372, "Arrow: foreign key -> referenced primary key.   PK = primary key, FK = foreign key (italic).   Blue = extension "
            "beyond the SRS.   10 tables.", "Arial", 6.3, D222)


SIZES = {
    "dfd_level0": (774, 280), "dfd_level1": (774, 492), "dfd_l2_report": (774, 196), "dfd_l2_nlp": (774, 180),
    "dfd_l2_assign": (774, 180), "dfd_l2_record": (774, 196), "er_diagram": (774, 478), "relational_page": (842, 595),
    "rel_schema_boxes": (774, 378),
}
