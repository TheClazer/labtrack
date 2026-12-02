"""LabTrack_DFD.pdf / .docx - follows VrikshaDB_DFD.pdf (4 landscape pages)."""
from common import Doc
from diagrams import SIZES as DS, dfd_level0
import dfd


def build():
    d = Doc("LabTrack_DFD", "LabTrack – Data Flow Diagrams", orientation="landscape")
    d.header("DATA FLOW DIAGRAMS (LEVEL 0, 1 AND 2)")
    d.fig(dfd_level0, *DS["dfd_level0"], caption=(
        "Fig. 1: Level 0 context diagram. LabTrack is one process (0.0) that exchanges data with five external entities: the lab user "
        "(student, faculty, lab assistant), the lab incharge, the technician, the administrator and the vendor."))
    d.h("Elements used in the diagrams")
    d.table([
        ["Symbol", "Name", "In LabTrack"],
        ["Green circle", "Process (number above the line)",
         "0.0 whole system; 1.0 to 7.0 at level 1; 1.1 to 4.5 at level 2. Each maps to a FastAPI route, a stored procedure or a trigger."],
        ["Grey box", "External entity",
         "LAB USER (student / faculty / lab_assistant role), LAB INCHARGE, TECHNICIAN, ADMINISTRATOR (all sign in with JWT), VENDOR (external service firm)."],
        ["Open box with D-id", "Data store",
         "D1-D6 are MySQL tables (D2 Laboratories, Equipment; D3 Failure_Reports; D4 Repairs, Repair_Parts; D5 Users, Technicians, Vendors, "
         "Spare_Parts; D6 Failure_Audit); D7, D8 are MongoDB (failure_nlp; technician_notes, diagnostic_logs, GridFS photos)."],
        ["Arrow with label", "Data flow", "Named data that moves; every flow into the system at level 0 appears again at level 1."],
    ], [1.3, 2.3, 10.5])
    d.pagebreak()
    d.fig(dfd.dfd_level1, *dfd.SIZES["dfd_level1"], docx_width=700, caption=(
        "Fig. 2: Level 1 diagram. 1.0 Report failure (POST /api/failures, sp_report_failure); 2.0 NLP classify and find similar "
        "(app/nlp.py, spaCy EntityRuler); 3.0 Assign repair (sp_assign_failure); 4.0 Record repair and parts (sp_complete_repair, "
        "Repair_Parts); 5.0 Close report (sp_close_failure); 6.0 Search, analytics and alerts (views, Pandas MTBF/MTTR); 7.0 Manage records "
        "(admin CRUD). Processes 1.0, 3.0 and 4.0 also write D6 and change equipment status in D2 through triggers (not drawn, to keep the "
        "figure legible)."))
    d.pagebreak()
    d.fig(dfd.dfd_l2_report, *dfd.SIZES["dfd_l2_report"], caption=(
        "Fig. 3: Level 2 of process 1.0. The form is validated (description 10 to 4000 characters, severity from the list, at most 4 images "
        "of 5 MB), the fault type is taken from the NLP result when 'auto' is chosen, sp_report_failure inserts the row "
        "(trg_fr_before_insert refuses retired equipment and a second open report of the same type), trg_fr_after_insert writes the "
        "'reported' audit row and takes equipment out of service for a critical fault, and the NLP tags and photos go to MongoDB."))
    d.space(10)
    d.fig(dfd.dfd_l2_nlp, *dfd.SIZES["dfd_l2_nlp"], caption=(
        "Fig. 4: Level 2 of process 2.0. A blank spaCy English pipeline with an EntityRuler tags COMPONENT and SYMPTOM phrases, weighted "
        "keyword scores pick the fault category, and failures on the same equipment (any time) or the same model (last 365 days) are "
        "ranked by Jaccard similarity of their tag sets."))
    d.pagebreak()
    d.fig(dfd.dfd_l2_assign, *dfd.SIZES["dfd_l2_assign"], caption=(
        "Fig. 5: Level 2 of process 3.0. Only the incharge of the laboratory (or an administrator) may assign; sp_assign_failure inserts "
        "a Repairs row in one transaction; trg_repair_before_insert refuses a resolved or closed report and a second active repair; "
        "trg_repair_after_insert marks the report 'assigned', the equipment 'under_repair' and writes the audit row."))
    d.space(10)
    d.fig(dfd.dfd_l2_record, *dfd.SIZES["dfd_l2_record"], caption=(
        "Fig. 6: Level 2 of process 4.0. The technician must own the repair; the outcome, action text (5 to 4000 characters), cost "
        "(0 or more) and part lines (quantity 1 to 500) are validated; part lines are inserted into Repair_Parts and sp_complete_repair "
        "completes the repair. trg_repair_after_update resolves the report, writes the audit rows and sets the equipment status."))
    return d.build()


if __name__ == "__main__":
    print(build())
