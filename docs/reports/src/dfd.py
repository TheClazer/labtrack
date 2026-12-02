"""LabTrack data flow diagrams, level 1 and level 2 (level 0 is in diagrams.py)."""
import math

from diagrams import Ext, Proc, Store, flow, hflow


def _ex(p, y, side=1):
    return p.x + side * math.sqrt(max(p.r ** 2 - (y - p.y) ** 2, 0))


def dfd_level1(cv):
    """Level 1 (W=774, H=492)."""
    user = Ext(0, 10, 80, 180, ["LAB USER"])
    inch = Ext(0, 208, 80, 272, ["LAB", "INCHARGE"])
    tech = Ext(694, 168, 80, 140, ["TECH-", "NICIAN"])
    adm = Ext(694, 352, 80, 76, ["ADMIN-", "ISTRATOR"])
    ven = Ext(694, 442, 80, 46, ["VENDOR"])
    p1 = Proc(215, 60, "1.0", ["Report", "failure"])
    p6 = Proc(215, 196, "6.0", ["Search,", "analytics", "and alerts"])
    p3 = Proc(215, 312, "3.0", ["Assign", "repair"])
    p5 = Proc(215, 424, "5.0", ["Close", "report"])
    p2 = Proc(585, 52, "2.0", ["NLP classify,", "find similar"])
    p4 = Proc(585, 240, "4.0", ["Record repair", "and parts"])
    p7 = Proc(585, 420, "7.0", ["Manage", "records"])
    d3 = Store(310, 64, "D3", ["FAILURE REPORTS", "(Failure_Reports)"], w=150)
    d2 = Store(310, 150, "D2", ["LABS, EQUIPMENT", "(Laboratories, Equipment)"], w=150)
    d4 = Store(310, 236, "D4", ["REPAIRS AND PARTS", "(Repairs, Repair_Parts)"], w=150)
    d5 = Store(310, 330, "D5", ["USERS, TECHNICIANS,", "VENDORS, SPARE_PARTS"], w=150)
    d6 = Store(310, 446, "D6", ["FAILURE AUDIT", "(Failure_Audit)"], w=150)
    d7 = Store(624, 104, "D7", ["FAILURE NLP", "(MongoDB failure_nlp)"], w=150)
    d8 = Store(500, 316, "D8", ["NOTES, LOGS, PHOTOS", "(MongoDB, GridFS)"], w=150)
    for n in (user, inch, tech, adm, ven, d3, d2, d4, d5, d6, d7, d8, p1, p6, p3, p5, p2, p4, p7):
        n.draw(cv)

    def H(x1, x2, y, lab, side="l"):
        hflow(cv, x1, x2, y, lab, side)

    # lab user
    H(80, _ex(p1, 50, -1), 50, "Failure details, photos")
    H(_ex(p1, 72, -1), 80, 72, "Failure ID, similar")
    H(80, _ex(p6, 166, -1), 166, "Search filters")
    H(_ex(p6, 180, -1), 80, 180, "Status, history")
    # lab incharge
    H(_ex(p6, 222, -1), 80, 222, "Dashboards, alerts")
    H(80, _ex(p3, 300, -1), 300, "Technician choice")
    H(_ex(p3, 322, -1), 80, 322, "Open reports")
    H(80, _ex(p5, 414, -1), 414, "Closure remarks")
    H(_ex(p5, 436, -1), 80, 436, "Close result")
    # 1.0 and 2.0
    flow(cv, p1, p2, "Description", pa=(_ex(p1, 30), 30), pb=(_ex(p2, 30, -1), 30), lx=400, ly=30)
    flow(cv, p2, p1, "Components, symptoms, fault type", pa=(_ex(p2, 46, -1), 46), pb=(_ex(p1, 46), 46), lx=400, ly=46, off=-3)
    H(_ex(p1, 80), 310, 80, "New report")
    flow(cv, d3, p2, ["Same equipment", "or model"], pa=(460, 74), pb=p2.anchor(460, 78), lx=494, ly=100, off=0, align="l")
    flow(cv, p2, d7, "NLP tags", pa=p2.anchor(650, 104), pb=(650, 104), both=True, lx=654, ly=94, align="l", off=0)
    # 6.0 reads
    flow(cv, d3, p6, "Reports", pa=(322, 96), pb=p6.anchor(322, 96), lx=296, ly=128, off=0)
    H(310, _ex(p6, 172), 172, "Warranty", "r")
    flow(cv, d4, p6, "Repairs, cost", pa=(322, 236), pb=p6.anchor(322, 236), lx=284, ly=244, off=4)
    # 3.0
    flow(cv, p3, d4, "New repair", pa=p3.anchor(310, 264), pb=(310, 264), lx=280, ly=280, off=4)
    flow(cv, d5, p3, "Technicians", pa=(310, 346), pb=p3.anchor(310, 340), lx=282, ly=356, off=6)
    # 5.0
    flow(cv, p5, d3, None, pa=(_ex(p5, 400), 400), pb=(460, 90), via=[(488, 400), (488, 90)])
    cv.text(492, 150, "'closed' status", "Arial", 7.2, align="l")
    flow(cv, p5, d6, "Audit row", pa=p5.anchor(310, 458), pb=(310, 458), lx=278, ly=476, off=4)
    # 4.0 technician
    H(694, _ex(p4, 228), 228, "Action, parts, cost", "r")
    H(_ex(p4, 252), 694, 252, "Assigned jobs", "r")
    H(_ex(p4, 250, -1), 460, 250, "Parts, outcome")
    flow(cv, p4, d8, "Completion note", pa=(585, 280), pb=(585, 316), lx=590, ly=301, align="l", off=0)
    flow(cv, tech, d8, "Notes, logs", pa=(694, 300), pb=(650, 324), lx=690, ly=316, align="r", off=0)
    # 7.0 admin and vendor
    H(694, _ex(p7, 400), 400, "Records", "r")
    H(_ex(p7, 420), 694, 420, "IDs, errors", "r")
    flow(cv, ven, p7, "Vendor details", pa=(694, 462), pb=p7.anchor(694, 462), lx=690, ly=482, align="r", off=4)
    flow(cv, p7, d2, None, pa=(_ex(p7, 432, -1), 432), pb=(460, 170), via=[(474, 432), (474, 170)])
    cv.text(470, 300, "Labs, equipment", "Arial", 7.2, align="r")
    flow(cv, p7, d5, "Users, technicians, parts", pa=p7.anchor(460, 352), pb=(460, 352), lx=548, ly=370, off=0, align="l")


# ---------------------------------------------------------------- level 2
XS = [200, 330, 460, 590, 718]


def _row_flow(cv, a, b, label):
    y = a.y
    x1, x2 = _ex(a, y), _ex(b, y, -1)
    flow(cv, a, b, label if isinstance(label, list) else [label], pa=(x1, y), pb=(x2, y), lx=(x1 + x2) / 2, ly=y)


def _ent_io(cv, ent, p, into, back, y_in=58, y_out=84):
    flow(cv, ent, p, into, pa=(80, y_in), pb=(_ex(p, y_in, -1), y_in), lx=84, ly=y_in, align="l")
    flow(cv, p, ent, back, pa=(_ex(p, y_out, -1), y_out), pb=(80, y_out), lx=84, ly=y_out, align="l")


def _return(cv, p, label):
    flow(cv, p, p, label, pa=(p.x, p.y - p.r), pb=(40, 22), via=[(p.x, 12), (40, 12)], lx=(p.x + 40) / 2, ly=12, off=-3)


def _down(cv, a, b_y, label, side="l"):
    x = a.x
    flow(cv, a, a, label, pa=(x, a.y + a.r), pb=(x, b_y), lx=x + (4 if side == "l" else -4), ly=134, align=side if side == "l" else "r", off=0)


def _up(cv, b, top_y, label, side="l"):
    x = b.x
    flow(cv, b, b, label, pa=(x, top_y), pb=(x, b.y + b.r), lx=x + (4 if side == "l" else -4), ly=134, align=side if side == "l" else "r", off=0)


def dfd_l2_report(cv):
    """Level 2 of 1.0 Report failure (W=774, H=190)."""
    u = Ext(0, 22, 80, 104, ["LAB USER"])
    y = 70
    p = [Proc(XS[0], y, "1.1", ["Validate", "form, photos"], 36), Proc(XS[1], y, "1.2", ["Classify", "fault type"], 36),
         Proc(XS[2], y, "1.3", ["Insert via", "sp_report_", "failure"], 36), Proc(XS[3], y, "1.4", ["Audit, set", "equipment", "status"], 36),
         Proc(XS[4], y, "1.5", ["Store tags,", "photos"], 36)]
    d3 = Store(400, 160, "D3", ["FAILURE REPORTS"], w=124, h=26)
    d6 = Store(536, 160, "D6", ["AUDIT, D2 EQUIP."], w=124, h=26)
    d7 = Store(676, 160, "D7", ["+ D8 (MongoDB)"], w=98, h=26)
    for n in (u, d3, d6, d7, *p):
        n.draw(cv)
    _ent_io(cv, u, p[0], ["Equipment, text,", "severity, photos"], "422 / 413 errors")
    _row_flow(cv, p[0], p[1], "Valid input")
    _row_flow(cv, p[1], p[2], ["Type (auto", "or chosen)"])
    _row_flow(cv, p[2], p[3], "failure_id")
    _row_flow(cv, p[3], p[4], ["NLP result,", "photo files"])
    _down(cv, p[2], 160, "INSERT (trigger checks)")
    _down(cv, p[3], 160, "Audit row; critical")
    cv.text(XS[3] + 4, 145, "-> out_of_service", "Arial", 7.2, align="l")
    _down(cv, p[4], 160, "Tags, GridFS", side="r")
    _return(cv, p[4], "Failure ID, NLP fault type, similar failures")


def dfd_l2_nlp(cv):
    """Level 2 of 2.0 NLP classify (W=774, H=190)."""
    src = Ext(0, 22, 80, 104, ["1.0 / 4.0", "(text)"])
    y = 70
    p = [Proc(XS[0], y, "2.1", ["Tokenise", "(spaCy en)"], 36), Proc(XS[1], y, "2.2", ["EntityRuler:", "COMPONENT,", "SYMPTOM"], 36),
         Proc(XS[2], y, "2.3", ["Weighted", "category", "score"], 36), Proc(XS[3], y, "2.4", ["Find", "candidate", "failures"], 36),
         Proc(XS[4], y, "2.5", ["Jaccard", "similarity"], 36)]
    d3 = Store(530, 160, "D3", ["FAILURE REPORTS"], w=124, h=26)
    d7 = Store(676, 160, "D7", ["FAILURE NLP"], w=98, h=26)
    for n in (src, d3, d7, *p):
        n.draw(cv)
    _ent_io(cv, src, p[0], "Description / note", "Tags, similar list")
    _row_flow(cv, p[0], p[1], "Tokens")
    _row_flow(cv, p[1], p[2], ["Components,", "symptoms"])
    _row_flow(cv, p[2], p[3], ["Category,", "confidence"])
    _row_flow(cv, p[3], p[4], ["Up to 200", "candidates"])
    _up(cv, p[3], 160, "Same equipment or model", side="r")
    _up(cv, p[4], 160, "Stored tags", side="l")
    _return(cv, p[4], "Tags + up to 8 similar failures (score >= 0.4; +0.15 for the same equipment)")


def dfd_l2_assign(cv):
    """Level 2 of 3.0 Assign repair (W=774, H=190)."""
    u = Ext(0, 22, 80, 104, ["LAB", "INCHARGE"])
    y = 70
    p = [Proc(XS[0], y, "3.1", ["Check role", "and lab"], 36), Proc(XS[1], y, "3.2", ["Call sp_", "assign_", "failure"], 36),
         Proc(XS[2], y, "3.3", ["Check open", "report, no", "active repair"], 36), Proc(XS[3], y, "3.4", ["Insert", "repair row"], 36),
         Proc(XS[4], y, "3.5", ["Set statuses,", "audit"], 36)]
    d2 = Store(146, 160, "D2", ["LABS"], w=96, h=26)
    d3 = Store(400, 160, "D3", ["FAILURE REPORTS"], w=124, h=26)
    d4 = Store(540, 160, "D4", ["REPAIRS"], w=100, h=26)
    d6 = Store(676, 160, "D6", ["AUDIT, D2"], w=98, h=26)
    for n in (u, d2, d3, d4, d6, *p):
        n.draw(cv)
    _ent_io(cv, u, p[0], ["failure_id,", "technician_id"], "403 / 409 message")
    _up(cv, p[0], 160, "incharge_id")
    _row_flow(cv, p[0], p[1], ["Allowed", "request"])
    _row_flow(cv, p[1], p[2], "New repair")
    _row_flow(cv, p[2], p[3], "Checks pass")
    _row_flow(cv, p[3], p[4], "repair_id")
    _up(cv, p[2], 160, "report_status")
    _down(cv, p[3], 160, "Repairs row")
    _down(cv, p[4], 160, "'assigned', under_repair", side="r")
    _return(cv, p[4], "repair_id (report 'assigned', equipment 'under_repair')")


def dfd_l2_record(cv):
    """Level 2 of 4.0 Record repair and parts (W=774, H=190)."""
    u = Ext(0, 22, 80, 104, ["TECH-", "NICIAN"])
    y = 70
    p = [Proc(XS[0], y, "4.1", ["Check owner", "of repair"], 36), Proc(XS[1], y, "4.2", ["Validate", "outcome,", "cost, parts"], 36),
         Proc(XS[2], y, "4.3", ["Insert", "Repair_Parts"], 36), Proc(XS[3], y, "4.4", ["sp_complete_", "repair"], 36),
         Proc(XS[4], y, "4.5", ["Save note", "(MongoDB)"], 36)]
    d5 = Store(146, 160, "D5", ["TECHNICIANS"], w=110, h=26)
    d4 = Store(400, 160, "D4", ["REPAIRS, PARTS"], w=120, h=26)
    d3 = Store(536, 160, "D3", ["REPORTS, AUDIT"], w=120, h=26)
    d8 = Store(676, 160, "D8", ["NOTES"], w=98, h=26)
    for n in (u, d5, d4, d3, d8, *p):
        n.draw(cv)
    _ent_io(cv, u, p[0], ["Outcome, action,", "cost, parts"], "403 / 422 / 409")
    _up(cv, p[0], 160, "user_id link")
    _row_flow(cv, p[0], p[1], "Own repair")
    _row_flow(cv, p[1], p[2], "Valid lines")
    _row_flow(cv, p[2], p[3], ["Lines", "flushed"])
    _row_flow(cv, p[3], p[4], "Action text")
    _down(cv, p[2], 160, "quantity_used")
    _down(cv, p[3], 160, "Triggers: resolved, audit")
    _down(cv, p[4], 160, "Note + NLP", side="r")
    _return(cv, p[4], "Saved; equipment back to 'working' or 'out_of_service'")


SIZES = {"dfd_level1": (774, 492), "dfd_l2_report": (774, 190), "dfd_l2_nlp": (774, 190), "dfd_l2_assign": (774, 190),
         "dfd_l2_record": (774, 190)}
