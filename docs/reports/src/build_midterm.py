"""LabTrack_Midterm_Report.pdf / .docx - follows VrikshaDB_Midterm_Report.pdf (portrait, 4 sections)."""
from common import Doc, val
from content import C, FKS_OF, MONGO, MYSQL_VER, PKS, RELATIONS, X, result_table, rows_of, showcase, sql_file, strip_comments


def sql_lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return val(v)
    return "'" + str(v).replace("'", "''") + "'"


def inserts(table, cols, rows, more):
    lines = [f"INSERT INTO {table} ({', '.join(cols)}) VALUES"]
    for i, r in enumerate(rows):
        lines.append(" (" + ",".join(sql_lit(v) for v in r) + ")" + ("," if i < len(rows) - 1 else ""))
    lines.append(f" -- ... {more} more rows")
    return "\n".join(lines)


def query_block(d, qid, title, limit=6):
    q = showcase(qid)
    d.qtitle(f"Q{qid}. {title}")
    d.code(q["sql"] + ";")
    t, n = result_table(q, limit)
    w = [1.0] * len(t[0])
    d.table(t, w, mono=list(range(len(t[0]))), first_bold=False, after=0)
    d.note(f"({n} rows{'; first ' + str(min(limit, n)) + ' shown' if n > limit else ''})")


def build():
    d = Doc("LabTrack_Midterm_Report", "LabTrack – Mid-Term Report")
    d.header("Mid-Term Report on Database Project")
    d.h("1. Tables created details")
    d.p(f"MySQL {MYSQL_VER} database **labtrack** holds the 10 tables below, plus 12 views, 4 stored functions, 9 stored procedures, "
        f"9 triggers and 13 secondary indexes. MongoDB holds failure_nlp ({MONGO.get('failure_nlp', 0)} documents), technician_notes "
        f"({MONGO.get('technician_notes', 0)}), diagnostic_logs ({MONGO.get('diagnostic_logs', 0)}) and the GridFS bucket photos.")
    d.table([["Table", "Purpose", "Primary key", "Foreign keys", "Rows"]] +
            [[n, purpose, PKS[n], FKS_OF[n], str(C[n])] for n, _, purpose in RELATIONS],
            [1.45, 2.4, 1.55, 1.75, 0.5], mono=[0, 2, 3], first_bold=False)
    d.h("2. Table creation queries (database/01_schema.sql, comments removed)")
    schema = sql_file("01_schema.sql")
    body = schema[schema.index("CREATE TABLE Users"):]
    d.code(strip_comments(body))
    d.h("3. Table population queries (scripts/seed.py)")
    d.p("The data is loaded by scripts/seed.py, which replays about two years of events in date order through the real triggers, so "
        "statuses and the audit trail come out exactly as the live application would produce them. It uses parameterised statements:")
    d.code('cur.execute("INSERT INTO Users (name, email, department, role, password_hash) VALUES (%s,%s,%s,%s,%s)",\n'
           '            (name, f"{handle}@{DOMAIN}", dept, role, pw))          # pw = bcrypt hash, never plain text\n'
           'cur.execute("""INSERT INTO Failure_Reports (equipment_id, reported_by, reported_date, failure_type,\n'
           '                                            description, severity) VALUES (%s,%s,%s,%s,%s,%s)""", (...))\n'
           'cur.execute("INSERT INTO Repairs (failure_id, technician_id, start_date) VALUES (%s,%s,%s)", (...))\n'
           'cur.execute("INSERT INTO Repair_Parts (repair_id, part_id, quantity_used) VALUES (%s,%s,%s) "\n'
           '            "ON DUPLICATE KEY UPDATE quantity_used = quantity_used + VALUES(quantity_used)", (...))')
    d.p("The rows below were read from the live database and are shown as equivalent INSERT statements:")
    labs = rows_of("labs")
    d.code(inserts("Laboratories", ["lab_id", "lab_name", "department", "building", "room_number", "incharge_id"], labs[:4],
                   C["Laboratories"] - 4))
    eq = rows_of("sample_equipment")
    d.code(inserts("Equipment", ["equipment_id", "lab_id", "equipment_name", "category", "manufacturer", "model_number",
                                 "serial_number", "purchase_date", "warranty_expiry", "equipment_status"], eq[:3], C["Equipment"] - 3))
    sp = rows_of("sample_parts")
    d.code(inserts("Spare_Parts", ["part_id", "part_name", "part_number", "unit_cost"], sp[:4], C["Spare_Parts"] - 4))
    fr = [r for r in rows_of("sample_failures") if str(r[5]).endswith(".")][:3]
    d.code(inserts("Failure_Reports", ["failure_id", "equipment_id", "reported_by", "reported_date", "failure_type", "description",
                                       "severity", "report_status"], fr, C["Failure_Reports"] - len(fr)))
    rp = rows_of("sample_repair_parts")
    d.code(inserts("Repair_Parts", ["repair_id", "part_id", "quantity_used"], rp[:4], C["Repair_Parts"] - 4))
    d.p(f"Row counts after seeding: {', '.join(f'{n} {C[n]}' for n, _, _ in RELATIONS)}.")
    d.h("4. Query execution for data retrieval (database/04_showcase_queries.sql, run on the live database)")
    query_block(d, 1, "Equipment inventory per laboratory and status (GROUP BY, conditional aggregation)")
    query_block(d, 4, "Mean time between failures per equipment (CTE and window function LAG)", 5)
    query_block(d, 5, "Mean time to repair by laboratory (derived downtime_days through v_repair_details)", 5)
    query_block(d, 8, "Technicians whose average repair time beats the overall average (subquery in HAVING)", 5)
    query_block(d, 14, "Audit trail: who reported, assigned and closed each failure (trigger-written table)", 4)
    query_block(d, 17, "Full repair history of equipment #1 (stored procedure sp_equipment_history)", 4)
    return d.build()


if __name__ == "__main__":
    print(build())
