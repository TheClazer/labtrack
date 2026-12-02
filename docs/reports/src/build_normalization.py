"""LabTrack_Normalization.pdf / .docx - follows VrikshaDB_Normalization.pdf (portrait, sections 1-13)."""
from common import Doc, DATA
from content import C, MONGO, RELATIONS, attr_markup, rows_of

U = DATA["unf_failure_id"]
FD_ = rows_of("unf_detail")[0]
REP = rows_of("unf_repairs")
PARTS = rows_of("unf_parts")
RED = rows_of("redund")[0]   # rp, distinct parts, ext repairs, equipment, labs, reports, failing equipment, reporters


def build():
    d = Doc("LabTrack_Normalization", "LabTrack – Normalized Tables")
    d.header("NORMALIZED TABLES (UP TO 3NF)")
    d.h("1. Aim and method")
    d.p("Normalization removes redundancy and the update, insert and delete anomalies that come with it. We start from one "
        "un-normalised (UNF) record for a real failure in the database, list the functional dependencies (FDs), and apply 1NF, 2NF and "
        "3NF step by step, then check BCNF. The final 10 tables are the ones created by database/01_schema.sql in MySQL "
        f"{DATA['version']}.")
    d.h("2. Un-normalised record (UNF)")
    (fid, rdate, ftype, sev, rstat, desc, eid, ename, cat, manu, model, serial, lid, lname, bld, room, inch, uid, rep, role) = FD_
    d.p(f"One register row for failure **#{fid}** as a lab assistant would first write it on paper. It was repaired twice by vendor "
        "technicians, so the last three rows hold several values in one cell.")
    rep_cell = "; ".join(f"#{r[0]} {r[6]} ({r[7]}, {r[9]}) {r[1]} to {r[2]}, {r[3]}, Rs {r[4]}" for r in REP)
    parts_cell = "; ".join(f"repair {p[0]}: {p[2]} ({p[3]}, Rs {p[4]}) x {p[5]}" for p in PARTS)
    d.table([
        ["Attribute", "Value in the UNF record"],
        ["failure_id, reported_date, failure_type, severity, report_status", f"{fid}, {rdate}, {ftype}, {sev}, {rstat}"],
        ["description", desc],
        ["equipment_id, equipment_name, category", f"{eid}, {ename}, {cat}"],
        ["manufacturer, model_number, serial_number", f"{manu}, {model}, {serial}"],
        ["lab_name, building, room_number, incharge", f"{lname}, {bld}, {room}, {inch}"],
        ["reported_by, reporter name, role", f"{uid}, {rep}, {role}"],
        ["repairs (technician, type, vendor, dates, outcome, cost)", rep_cell],
        ["vendor contact", "e-mail, phone and address of the vendor, once per repair"],
        ["parts used (name, number, unit cost, quantity)", parts_cell],
    ], [2.3, 4.9])
    d.p(f"**Anomalies if the whole database were one such sheet ({C['Failure_Reports']} reports, {C['Repairs']} repairs, "
        f"{C['Repair_Parts']} part lines):**")
    d.bullets([
        f"**Redundancy:** '{lname} / {bld} / {room}' is repeated for every failure of every item in that laboratory; the vendor's "
        "contact details are repeated for every repair its technicians do; the name and unit cost of a part is repeated on every line "
        "that uses it.",
        "**Update anomaly:** a vendor that changes its phone number would have to be corrected in every repair row of its technicians; "
        "a missed row leaves two different numbers.",
        "**Insertion anomaly:** a new laboratory, equipment item, vendor or spare part cannot be recorded until a failure exists for it.",
        "**Deletion anomaly:** deleting the only failure of an item also loses the item's serial number, warranty and laboratory.",
    ])
    d.h("3. Functional dependencies")
    d.table([
        ["FD", "Dependency", "Reason"],
        ["FD1", "user_id -> name, email, department, role, password_hash, created_at; email -> user_id", "One account per person; e-mail is unique"],
        ["FD2", "lab_id -> lab_name, department, building, room_number, incharge_id; lab_name -> lab_id; (building, room_number) -> lab_id",
         "A laboratory has one room and one incharge"],
        ["FD3", "equipment_id -> lab_id, equipment_name, category, manufacturer, model_number, serial_number, purchase_date, "
                "warranty_expiry, equipment_status; serial_number -> equipment_id", "Facts of one physical item"],
        ["FD4", "failure_id -> equipment_id, reported_by, reported_date, failure_type, description, severity, report_status",
         "One report, one item, one reporter"],
        ["FD5", "vendor_id -> vendor_name, contact_email, contact_number, address; vendor_name -> vendor_id", "Vendor facts"],
        ["FD6", "technician_id -> name, specialization, contact_number, technician_type, vendor_id, user_id; user_id -> technician_id",
         "One login per technician (user_id may be NULL)"],
        ["FD7", "repair_id -> failure_id, technician_id, start_date, completion_date, action_taken, repair_cost, repair_outcome",
         "One repair attempt"],
        ["FD8", "part_id -> part_name, part_number, unit_cost; part_number -> part_id", "Catalogue facts"],
        ["FD9", "(repair_id, part_id) -> quantity_used", "Quantity depends on both"],
        ["FD10", "audit_id -> failure_id, action, old_value, new_value, performed_by, performed_at, remarks", "One history event"],
    ], [0.45, 4.9, 1.85])

    d.h("4. First normal form (1NF): atomic values, a key for every table")
    d.p("The cells that hold lists are split. Each repeating group becomes its own table with a primary key, so every cell holds one value:")
    d.table([
        ["Repeating group", "New table", "Primary key", f"Rows for failure {fid}"],
        ["repairs with technician, dates, cost, outcome", "Repairs", "repair_id", f"{len(REP)} (repairs {', '.join(str(r[0]) for r in REP)})"],
        ["parts used with quantity", "Repair_Parts", "(repair_id, part_id)", f"{len(PARTS)}"],
        ["audit history of the report", "Failure_Audit", "audit_id", "one per event"],
        ["photos, notes, logs (free form)", "MongoDB collections", "_id + failure_id", "documents"],
    ], [2.4, 1.7, 1.7, 1.5])
    d.h("5. Second normal form (2NF): no partial dependency")
    d.p("2NF matters only for tables with a composite key. After 1NF, Repair_Parts has the key (repair_id, part_id); part_name, "
        "part_number and unit_cost depend on ~~part~~ of that key (part_id), and the technician, dates and cost depend only on repair_id. "
        "They are moved out:")
    d.table([
        ["Partial dependency found", "Moved to", "Key now"],
        ["part_id -> part_name, part_number, unit_cost", "Spare_Parts", "part_id"],
        ["repair_id -> failure_id, technician_id, start_date, completion_date, action_taken, repair_cost, repair_outcome", "Repairs", "repair_id"],
    ], [4.6, 1.3, 1.3])
    d.p("What stays in Repair_Parts depends on the **whole** key: quantity_used needs both the repair and the part (FD9). Every other "
        "table has a single-column key, so all tables are in 2NF. Repair_Parts is the associative table that resolves the M:N "
        "relationship USES between Repair and Spare Part.")
    d.h("6. Third normal form (3NF): no transitive dependency")
    d.p("In the 1NF report table, failure_id -> equipment_id -> lab_id -> building would be **transitive**, and so would "
        "repair_id -> technician_id -> vendor_id -> contact_number. Removing them gives Equipment, Laboratories, Technicians and "
        "Vendors, and the dependent tables keep only the foreign keys:")
    d.table([
        ["Before (transitive)", "After (3NF)"],
        ["Failure(failure_id, ..., equipment_id, **equipment_name, serial_number, lab_id, lab_name, building**, reported_by, "
         "**reporter_name, role**)",
         "Failure_Reports(failure_id, equipment_id, reported_by, ...); Equipment(equipment_id, lab_id, ...); "
         "Laboratories(lab_id, lab_name, building, room_number, incharge_id); Users(user_id, name, role, ...)"],
        ["Repair(repair_id, ..., technician_id, **technician_name, vendor_id, vendor_phone, vendor_address**)",
         "Repairs(repair_id, failure_id, technician_id, ...); Technicians(technician_id, ..., vendor_id); "
         "Vendors(vendor_id, vendor_name, contact_email, contact_number, address)"],
    ], [3.4, 3.8], first_bold=False)
    d.p("In every final table each determinant is a key or a candidate key (email, lab_name, (building, room_number), serial_number, "
        "vendor_name, part_number, Technicians.user_id), so the tables also satisfy **BCNF**. Two points are stated plainly rather than "
        "hidden: (1) Technicians.technician_type can be derived from whether vendor_id is NULL; it is kept because the SRS lists it, and "
        "the CHECK ck_technicians_vendor makes the two columns agree, so the redundancy cannot become inconsistent. (2) In the sample "
        f"data every model belongs to one category ({rows_of('distinct_categories')[0][1]} models, {rows_of('distinct_categories')[0][0]} "
        "categories); this is a business habit, not a rule the database enforces, so category stays on Equipment. The derived "
        "attribute **downtime_days** (completion_date - start_date) is not stored at all: fn_downtime_days computes it in v_repair_details.")
    d.h("7. Final normalized tables")
    d.table([["Table", "Attributes (underlined = PK, italic = FK)", "Rows"]] +
            [[n, attr_markup(a), str(C[n])] for n, a, _ in RELATIONS], [1.35, 5.4, 0.55])
    d.h("8. Lossless-join check and result")
    d.bullets([
        f"Joining Repairs with Failure_Reports, Equipment, Laboratories and Technicians through their foreign keys returns exactly "
        f"**{rows_of('chk_join_repairs')[0][0]} rows**, the row count of Repairs ({C['Repairs']}): no row is lost and none is invented "
        "(view v_repair_details).",
        f"Joining Repair_Parts with Repairs and Spare_Parts returns {rows_of('chk_join_rp')[0][0]} rows, the row count of Repair_Parts.",
        f"Each fact is stored once: {C['Laboratories']} laboratories, {C['Vendors']} vendors, {C['Spare_Parts']} spare parts, "
        f"{C['Users']} users.",
        f"Semi-structured technician notes, diagnostic readings and NLP tags are not forced into tables: MongoDB holds "
        f"{MONGO.get('technician_notes', 0)} notes, {MONGO.get('diagnostic_logs', 0)} diagnostic logs and "
        f"{MONGO.get('failure_nlp', 0)} NLP documents that refer to failure_id and equipment_id.",
        "Derived values (downtime_days, parts cost, MTBF, MTTR, failure counts) are computed by views, functions and Pandas so that they "
        "cannot become stale.",
    ])
    d.h("9. Verification of every table")
    d.table([
        ["Table", "Candidate keys", "Normal form check"],
        ["Users", "user_id; email", "Atomic; only determinants are keys: BCNF"],
        ["Laboratories", "lab_id; lab_name; (building, room_number)", "Three candidate keys, all determinants: BCNF"],
        ["Equipment", "equipment_id; serial_number", "Lab facts removed (reached through lab_id): BCNF"],
        ["Failure_Reports", "failure_id", "Equipment and reporter facts removed: BCNF"],
        ["Vendors", "vendor_id; vendor_name", "BCNF"],
        ["Technicians", "technician_id; user_id (when present)", "Vendor contact removed; technician_type agrees with vendor_id by CHECK: BCNF"],
        ["Repairs", "repair_id", "downtime_days not stored; parts in Repair_Parts: BCNF"],
        ["Spare_Parts", "part_id; part_number", "BCNF"],
        ["Repair_Parts", "(repair_id, part_id)", "quantity_used depends on the whole key: BCNF"],
        ["Failure_Audit", "audit_id", "BCNF; append-only history written by triggers"],
    ], [1.3, 2.4, 3.5])
    d.h("10. Redundancy removed, measured on the live data")
    d.table([
        ["Fact", "If kept in one flat sheet", "In the normalized schema", "Copies avoided"],
        ["Laboratory name, building, room, incharge", f"{RED[3]} equipment rows", f"{RED[4]} Laboratories rows", str(RED[3] - RED[4])],
        ["Equipment name, model, serial, warranty", f"{RED[5]} failure rows", f"{RED[6]} items that failed", str(RED[5] - RED[6])],
        ["Reporter name, department, role", f"{RED[5]} failure rows", f"{RED[7]} reporting users", str(RED[5] - RED[7])],
        ["Vendor e-mail, phone, address", f"{RED[2]} repairs by vendor technicians", f"{C['Vendors']} Vendors rows", str(RED[2] - C['Vendors'])],
        ["Part name, number, unit cost", f"{RED[0]} repair-part lines", f"{RED[1]} Spare_Parts rows", str(RED[0] - RED[1])],
    ], [2.4, 1.9, 1.8, 1.1])
    d.p("**Update example.** Correcting a vendor's phone number is a single-row change in the normalized schema, whereas the flat sheet "
        "would need one edit per repair done by that vendor's technicians:")
    d.code("UPDATE Vendors SET contact_number = :new_number WHERE vendor_id = :vendor_id;   -- 1 row; every repair sees it through technician_id -> vendor_id")
    d.p("**Insert example.** A new laboratory, item, vendor or part can be stored before any failure uses it; **delete example:** "
        "deleting a failure report never removes its equipment (fk_failures_equipment is ON DELETE RESTRICT in the other direction), and "
        "a laboratory that still owns equipment cannot be deleted (fk_equipment_lab, RESTRICT). One consequence of storing the part price "
        "once: parts cost is computed from the current unit_cost, so a price change also re-values past repairs; keeping the price paid "
        "in Repair_Parts would be a deliberate denormalisation and is not done.")
    d.h("11. Higher normal forms and the multi-valued facts")
    d.p(f"A failure report has several repairs and, independently, several photographs and technician notes. Keeping them in one table "
        f"would create multi-valued dependencies (failure_id ->> repair_id, failure_id ->> photo) and 4NF anomalies: failure {fid} with "
        f"{len(REP)} repairs and 3 photos would need {len(REP) * 3} rows, and every new photo would have to be repeated for each repair. "
        "LabTrack stores each independent set separately (Repairs in MySQL, photos in GridFS and notes in technician_notes, each keyed by "
        "failure_id), so the design is also in **4NF**. Joining again is lossless because each join uses a foreign key to a primary key.")
    d.h("12. Integrity rules that go with the normalized design")
    d.table([
        ["Rule type", "Examples in the database (names from 01_schema.sql)"],
        ["Primary keys", "10 tables (pk_users, pk_labs, pk_equipment, pk_failures, pk_vendors, pk_technicians, pk_repairs, pk_parts, "
                         "pk_repair_parts, pk_audit); MySQL stores each under the index name PRIMARY"],
        ["Foreign keys", "12: fk_labs_incharge (SET NULL), fk_equipment_lab, fk_failures_equipment, fk_failures_reporter (RESTRICT), "
                         "fk_repairs_failure, fk_rp_repair, fk_audit_failure (CASCADE), fk_repairs_tech, fk_rp_part (RESTRICT), "
                         "fk_technicians_vendor (NO ACTION), fk_technicians_user, fk_audit_user (SET NULL)"],
        ["UNIQUE", "uq_users_email, uq_labs_name, uq_labs_room, uq_equipment_serial, uq_vendors_name, uq_technicians_user, uq_parts_number"],
        ["CHECK", "ck_users_email, ck_equipment_warranty, ck_failures_desc, ck_vendors_phone, ck_technicians_vendor, ck_repairs_dates, "
                  "ck_repairs_cost, ck_repairs_outcome, ck_parts_cost, ck_repair_parts_q"],
        ["Triggers", "9: trg_fr_before_insert, trg_fr_after_insert, trg_fr_before_update, trg_fr_after_update, trg_repair_before_insert, "
                     "trg_repair_after_insert, trg_repair_before_update, trg_repair_after_update, trg_equipment_before_update"],
        ["Indexes", f"13 secondary indexes (12 B-tree, 1 FULLTEXT) on the search columns; {rows_of('index_count')[0][0]} index "
                    "entries in all, including primary, unique and foreign-key indexes, so the joins that normalization creates stay fast"],
    ], [1.1, 6.1])
    d.h("13. Why MongoDB holds some data")
    d.p("Technician notes, diagnostic logs (readings such as supply voltage or a beep code, different for every instrument), photographs "
        "and NLP tags are written by many people, differ in which fields they have and are never joined to each other, so a fixed set of "
        "columns would be mostly empty. Each MongoDB document is self-contained and stores failure_id, equipment_id (and repair_id for "
        "notes) as references that the backend checks against MySQL before it writes. This is a deliberate split: strongly related, "
        "constrained data stays normalized in MySQL; sparse, append-only records stay flexible in MongoDB.")
    return d.build()


if __name__ == "__main__":
    print(build())
