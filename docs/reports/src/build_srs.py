"""LabTrack_SRS_ER_Schema.pdf / .docx - follows VrikshaDB_SRS_ER_Schema.pdf
(2 portrait SRS pages, then landscape ER page and landscape schema page)."""
from common import Doc
from content import C, FUNCTIONAL, HARDWARE, MONGO, NONFUNCTIONAL, SOFTWARE, relation_table
from diagrams import SIZES, er_diagram, rel_schema_boxes


def build():
    d = Doc("LabTrack_SRS_ER_Schema", "LabTrack – SRS, ER Diagram and Schema")
    d.header("Software Requirement Specification")
    d.h("1. Hardware Requirement Specification")
    d.p("LabTrack runs on one ordinary computer: MySQL, MongoDB and the FastAPI server together; users need only a web browser.")
    d.table(HARDWARE, [1.25, 3.7, 2.2])
    d.h("2. Software Requirement Specification")
    d.table(SOFTWARE, [1.45, 3.0, 2.7])
    d.p("**Choice of DBMS.** Laboratories, users, equipment, failure reports, repairs, technicians, vendors and spare parts have a fixed "
        "shape and many relationships, so they live in MySQL (joins, keys, CHECK constraints, triggers, ACID transactions). Technician "
        "notes, diagnostic logs (free-form readings such as supply voltages or beep codes), photographs and NLP-extracted tags vary from "
        "record to record and are never joined to each other, so they live in MongoDB; every document carries failure_id and "
        "equipment_id (and repair_id for notes) so the backend can attach it to the matching MySQL row.")
    d.h("3. Functional Requirements")
    d.p("Users: **Lab user** (student, faculty or lab assistant), **Technician** (internal or vendor), **Lab incharge** and "
        "**Administrator**, each a value of Users.role. Every request carries a JWT; the backend checks the role before it runs any SQL "
        "and tags the MySQL session with the user id (@app_user_id) so the audit triggers know who acted.")
    d.table(FUNCTIONAL, [0.45, 4.25, 2.45])
    d.h("4. Non-Functional Requirements")
    d.table(NONFUNCTIONAL, [1.1, 6.0])

    d.pagebreak("landscape")
    d.header("Entity Relationship Diagram and Schema")
    d.p("Rectangle = entity; ellipse = attribute (underlined = primary key, dashed = derived); diamond = relationship; double line = total "
        "participation; 1 / N / M = cardinality.", size=5.4)
    d.p("Dashed grey and blue items are implementation extensions beyond the SRS ER diagram: Users.password_hash (sign-in) and the "
        "FAILURE_AUDIT entity written by triggers. The technician login link (Technicians.user_id) is shown in Figure 2.", size=5.4)
    d.fig(er_diagram, *SIZES["er_diagram"], scale=0.7, docx_width=490,
          caption="**Figure 1: ER diagram (Chen notation): 8 entities and 8 relationships from the SRS; FAILURE_AUDIT and LOGS (dashed) "
                  "are extensions.**", bold_caption=True)
    d.p("**Mapping.** The 1:N relationships MANAGES, HAS, EXPERIENCES, REPORTS, RESOLVED_BY, PERFORMS and EMPLOYS are mapped by putting "
        "the key of the '1' side into the 'N' side: Laboratories.incharge_id (nullable, ON DELETE SET NULL), Equipment.lab_id and "
        "Failure_Reports.equipment_id (NOT NULL, total participation), Failure_Reports.reported_by, Repairs.failure_id and "
        "Repairs.technician_id (NOT NULL), Technicians.vendor_id (NULL for internal technicians). The M:N relationship USES becomes "
        "Repair_Parts with the composite key (repair_id, part_id) and the attribute quantity_used. The derived attribute downtime_days "
        "(completion_date - start_date) is computed by fn_downtime_days and is not stored.")
    d.pagebreak()
    d.fig(rel_schema_boxes, *SIZES["rel_schema_boxes"], scale=0.82, docx_width=600,
          caption="**Figure 2: Relational schema of LabTrack (10 tables) with foreign-key arrows.**", bold_caption=True)
    t = relation_table()
    d.table(t, [1.2, 8.0], mono=[0], first_bold=False)
    d.p(f"Views: v_repair_details, v_failure_details, v_equipment_overview, v_open_failures, v_repeat_failure_alerts, v_warranty_alerts, "
        f"v_lab_health, v_technician_workload, v_part_consumption, v_model_reliability, v_latest_repair, v_repair_parts_cost. "
        f"Procedures: sp_report_failure, sp_assign_failure, sp_start_repair, sp_complete_repair, sp_close_failure and four report "
        f"procedures. Functions: fn_downtime_days, fn_failure_count, fn_warranty_state, fn_event_time. 9 triggers. MongoDB: failure_nlp "
        f"({MONGO.get('failure_nlp', 0)} documents), technician_notes ({MONGO.get('technician_notes', 0)}), diagnostic_logs "
        f"({MONGO.get('diagnostic_logs', 0)}), GridFS photos.")
    return d.build()


if __name__ == "__main__":
    print(build())
