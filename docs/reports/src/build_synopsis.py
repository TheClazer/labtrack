"""LabTrack_DBMS_Synopsis_Updated.pdf / .docx - same template as the original
synopsis (header block, title/team table, sections 1-7), updated to describe
the system as it is now built."""
from common import Doc
from content import C, MONGO, MYSQL_VER

TABLES = [
    ["TABLES", "ATTRIBUTES"],
    ["Laboratories", "lab_id (Primary), lab_name, department, building, room_number, incharge_id (Foreign)"],
    ["Users", "user_id (Primary), name, email, department, role, password_hash"],
    ["Equipment", "equipment_id (Primary), lab_id (Foreign), equipment_name, category, manufacturer, model_number, serial_number, "
                  "purchase_date, warranty_expiry, equipment_status"],
    ["Failure Reports", "failure_id (Primary), equipment_id (Foreign), reported_by (Foreign), reported_date, failure_type, description, "
                        "severity, report_status"],
    ["Technicians", "technician_id (Primary), name, specialization, contact_number, technician_type, vendor_id (Foreign), "
                    "user_id (Foreign)"],
    ["Vendors", "vendor_id (Primary), vendor_name, contact_email, contact_number, address"],
    ["Repairs", "repair_id (Primary), failure_id (Foreign), technician_id (Foreign), start_date, completion_date, action_taken, "
                "repair_cost, repair_outcome"],
    ["Spare Parts", "part_id (Primary), part_name, part_number, unit_cost"],
    ["Repair Parts", "repair_id (Primary, Foreign), part_id (Primary, Foreign), quantity_used"],
    ["Failure Audit", "audit_id (Primary), failure_id (Foreign), action, old_value, new_value, performed_by (Foreign), performed_at, "
                      "remarks (written only by triggers)"],
]


def build():
    d = Doc("LabTrack_DBMS_Synopsis_Updated", "LabTrack – Synopsis")
    d.header("Synopsis")
    d.h("1. Introduction")
    d.p("Laboratories in an engineering college depend on a large inventory of equipment such as computers, oscilloscopes, "
        "microcontroller kits, power supplies, network devices and measurement instruments. When this equipment fails, the fault, the "
        "repair, the parts replaced and the cost are usually recorded in paper registers, spreadsheets or informal messages. **LabTrack: "
        "Laboratory Equipment Failure and Repair Information System** centralizes equipment details, failure reports, repair history, "
        "technician and vendor information and spare-part usage for the college laboratories, and makes that history searchable for lab "
        "staff, technicians and the department.")
    d.h("2. Existing System")
    d.p("Equipment details, warranty information, failure complaints and repair records are kept in separate stock registers, "
        "spreadsheets, e-mails and verbal communication with lab assistants and vendors. Nothing tracks the status of a faulty device, "
        "spots equipment that fails repeatedly, monitors warranty and repair costs or analyzes the failure history. Repairs are delayed, "
        "the same faults recur, and repair-or-replace decisions are made without reliable data.")
    d.h("3. Proposed System")
    d.p("LabTrack is a web application backed by MySQL and MongoDB. A lab user reports a failure with a description, severity and "
        "optional photographs; the lab incharge assigns it to an in-house technician or a vendor engineer; the technician records the "
        "repair, spare parts and cost; the incharge verifies and closes it. Every step runs as a stored procedure in one transaction, and "
        "triggers keep the equipment status and an audit trail (who reported, assigned and closed each failure) up to date. The "
        "description is read by rule-based NLP (spaCy) to suggest the fault type and find similar past failures. Dashboards show MTBF, "
        "MTTR, downtime, repair spend, lab health, warranty alerts and equipment failing more often. Access is role-based (lab user, "
        "technician, lab incharge, administrator) with bcrypt passwords and JWT sessions. The application also exposes the database "
        "itself: a live schema diagram read from information_schema, the exact SQL behind every screen, a Query Lab of 20 queries with "
        "their execution plans, and a Rules page that tries to break each constraint and trigger inside a rolled-back transaction.")
    d.h("4. Relational Database Structure")
    d.p(f"The MySQL {MYSQL_VER} database holds 10 tables normalized to 3NF (BCNF), with 9 triggers, 9 stored procedures, 4 functions and 12 "
        "views. Laboratories link to Equipment, Equipment to Failure Reports, Failure Reports to Repairs. Repairs are carried out by "
        "Technicians, who may belong to external Vendors, and use Spare Parts through the Repair Parts junction table. Users file failure "
        "reports and act as laboratory incharges. Primary keys, foreign keys with RESTRICT, CASCADE or SET NULL rules, UNIQUE and CHECK "
        "constraints enforce the data rules; the derived attribute downtime_days is computed, never stored. Sample data: "
        f"{C['Laboratories']} laboratories, {C['Equipment']} equipment items, {C['Failure_Reports']} failure reports and "
        f"{C['Repairs']} repairs over two years.")
    d.table(TABLES, [1.5, 5.6])
    d.h("5. RDBMS / NoSQL Integration")
    d.p("MySQL (RDBMS) stores the structured data: laboratories, users, equipment, failure reports, repairs, technicians, vendors, spare "
        "parts and the audit trail. MongoDB (NoSQL) stores the flexible content: NLP-extracted failure tags (failure_nlp, "
        f"{MONGO.get('failure_nlp', 0)} documents), technician notes ({MONGO.get('technician_notes', 0)}), diagnostic logs with free-form "
        f"readings ({MONGO.get('diagnostic_logs', 0)}) and photographs of faulty equipment in GridFS. The Python (FastAPI) backend "
        "integrates both through the common identifiers equipment_id and failure_id, so each document is shown next to its MySQL row. "
        "If MongoDB is unreachable the relational features keep working and only the document features are unavailable.")
    d.h("6. Societal Concern")
    d.p("LabTrack addresses unreliable and unmanaged equipment maintenance in educational laboratories. Faster fault reporting and "
        "repair tracking reduce downtime, so students lose fewer practical sessions. The maintenance history supports informed "
        "repair-or-replace decisions and responsible use of institutional funds, and extending equipment life reduces electronic waste. "
        "Critical faults automatically take equipment out of service, which improves laboratory safety. Role-based access, an "
        "audit row for every action, and vendor contact details visible only to authorized roles keep user and vendor information "
        "handled responsibly.")
    d.h("7. Innovative Experiment")
    d.p("Rule-based NLP (a spaCy EntityRuler with component and symptom patterns) extracts the faulty component, symptoms and fault "
        "category from failure descriptions and technician notes, and groups similar failures by tag similarity on the same equipment "
        "or model. From the failure and repair history the system computes mean time between failures, mean time to repair and failure "
        "frequency per equipment model, and flags equipment whose gap between failures keeps shrinking as candidates for preventive "
        "maintenance or replacement. This moves the system from record keeping to data-driven maintenance planning.")
    return d.build()


if __name__ == "__main__":
    print(build())
