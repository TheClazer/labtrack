-- =====================================================================
--  LabTrack  File 03 : views used by the application and dashboards
-- =====================================================================

-- Cost of spare parts per repair (helper).
CREATE OR REPLACE VIEW v_repair_parts_cost AS
SELECT rp.repair_id,
       SUM(rp.quantity_used)                 AS parts_count,
       SUM(rp.quantity_used * sp.unit_cost)  AS parts_cost
  FROM Repair_Parts rp
  JOIN Spare_Parts  sp ON sp.part_id = rp.part_id
 GROUP BY rp.repair_id;

-- Every repair with its context and the derived downtime_days.
CREATE OR REPLACE VIEW v_repair_details AS
SELECT r.repair_id, r.failure_id, r.technician_id,
       r.start_date, r.completion_date, r.action_taken, r.repair_outcome,
       r.repair_cost,
       COALESCE(pc.parts_cost, 0)                     AS parts_cost,
       r.repair_cost + COALESCE(pc.parts_cost, 0)     AS total_cost,
       fn_downtime_days(r.start_date, r.completion_date) AS downtime_days,
       f.equipment_id, f.failure_type, f.severity, f.reported_date, f.report_status,
       e.equipment_name, e.category, e.manufacturer, e.model_number, e.serial_number,
       l.lab_id, l.lab_name,
       t.name AS technician_name, t.technician_type, t.vendor_id,
       v.vendor_name
  FROM Repairs r
  JOIN Failure_Reports f   ON f.failure_id = r.failure_id
  JOIN Equipment e         ON e.equipment_id = f.equipment_id
  JOIN Laboratories l      ON l.lab_id = e.lab_id
  JOIN Technicians t       ON t.technician_id = r.technician_id
  LEFT JOIN Vendors v      ON v.vendor_id = t.vendor_id
  LEFT JOIN v_repair_parts_cost pc ON pc.repair_id = r.repair_id;

-- Latest repair per failure (window function).
CREATE OR REPLACE VIEW v_latest_repair AS
SELECT * FROM (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY r.failure_id
                                   ORDER BY r.start_date DESC, r.repair_id DESC) AS rn
      FROM Repairs r
) x WHERE x.rn = 1;

-- Failure reports with equipment, lab, reporter and current assignee.
CREATE OR REPLACE VIEW v_failure_details AS
SELECT f.failure_id, f.equipment_id, f.reported_by, f.reported_date,
       f.failure_type, f.description, f.severity, f.report_status,
       e.equipment_name, e.category, e.manufacturer, e.model_number,
       e.serial_number, e.equipment_status,
       l.lab_id, l.lab_name, l.incharge_id,
       u.name AS reporter_name, u.role AS reporter_role,
       lr.repair_id AS current_repair_id, lr.technician_id AS current_technician_id,
       t.name AS current_technician, t.technician_type AS current_technician_type,
       v.vendor_name AS current_vendor,
       (SELECT COUNT(*) FROM Repairs r2 WHERE r2.failure_id = f.failure_id) AS repair_count
  FROM Failure_Reports f
  JOIN Equipment e      ON e.equipment_id = f.equipment_id
  JOIN Laboratories l   ON l.lab_id = e.lab_id
  JOIN Users u          ON u.user_id = f.reported_by
  LEFT JOIN v_latest_repair lr ON lr.failure_id = f.failure_id
  LEFT JOIN Technicians t      ON t.technician_id = lr.technician_id
  LEFT JOIN Vendors v          ON v.vendor_id = t.vendor_id;

-- One row per equipment item with reliability counters.
CREATE OR REPLACE VIEW v_equipment_overview AS
SELECT e.equipment_id, e.lab_id, l.lab_name, l.department,
       e.equipment_name, e.category, e.manufacturer, e.model_number,
       e.serial_number, e.purchase_date, e.warranty_expiry, e.equipment_status,
       fn_warranty_state(e.warranty_expiry)             AS warranty_state,
       COALESCE(fs.failure_count, 0)                    AS failure_count,
       COALESCE(fs.open_failures, 0)                    AS open_failures,
       COALESCE(fs.failures_12m, 0)                     AS failures_12m,
       fs.last_failure_date,
       COALESCE(rs.total_repair_cost, 0)                AS total_repair_cost,
       COALESCE(rs.total_downtime_days, 0)              AS total_downtime_days
  FROM Equipment e
  JOIN Laboratories l ON l.lab_id = e.lab_id
  LEFT JOIN (
        SELECT equipment_id,
               COUNT(*) AS failure_count,
               SUM(report_status IN ('reported','assigned','in_progress')) AS open_failures,
               SUM(reported_date >= CURDATE() - INTERVAL 12 MONTH)          AS failures_12m,
               MAX(reported_date) AS last_failure_date
          FROM Failure_Reports GROUP BY equipment_id
  ) fs ON fs.equipment_id = e.equipment_id
  LEFT JOIN (
        SELECT equipment_id,
               SUM(total_cost)    AS total_repair_cost,
               SUM(downtime_days) AS total_downtime_days
          FROM v_repair_details GROUP BY equipment_id
  ) rs ON rs.equipment_id = e.equipment_id;

-- Open (unresolved) failures.
CREATE OR REPLACE VIEW v_open_failures AS
SELECT * FROM v_failure_details
 WHERE report_status IN ('reported','assigned','in_progress');

-- Alert: equipment with repeated failures
--   3+ failures in the last 365 days, or the same failure type twice in 180 days.
CREATE OR REPLACE VIEW v_repeat_failure_alerts AS
SELECT e.equipment_id, e.equipment_name, e.model_number, e.serial_number,
       l.lab_id, l.lab_name,
       SUM(f.reported_date >= CURDATE() - INTERVAL 365 DAY) AS failures_365d,
       MAX(f.reported_date) AS last_failure,
       (SELECT f2.failure_type FROM Failure_Reports f2
         WHERE f2.equipment_id = e.equipment_id
           AND f2.reported_date >= CURDATE() - INTERVAL 180 DAY
         GROUP BY f2.failure_type HAVING COUNT(*) >= 2
         ORDER BY COUNT(*) DESC LIMIT 1) AS recurring_type
  FROM Equipment e
  JOIN Laboratories l    ON l.lab_id = e.lab_id
  JOIN Failure_Reports f ON f.equipment_id = e.equipment_id
 WHERE e.equipment_status <> 'retired'
 GROUP BY e.equipment_id, e.equipment_name, e.model_number, e.serial_number, l.lab_id, l.lab_name
HAVING failures_365d >= 3 OR recurring_type IS NOT NULL;

-- Alert: warranty expiring in 60 days, or recently expired with an open fault.
CREATE OR REPLACE VIEW v_warranty_alerts AS
SELECT e.equipment_id, e.equipment_name, e.serial_number, e.model_number,
       l.lab_id, l.lab_name, e.warranty_expiry,
       DATEDIFF(e.warranty_expiry, CURDATE()) AS days_left,
       CASE WHEN e.warranty_expiry >= CURDATE() THEN 'expiring'
            ELSE 'expired_with_open_fault' END AS alert_type
  FROM Equipment e
  JOIN Laboratories l ON l.lab_id = e.lab_id
 WHERE e.equipment_status <> 'retired'
   AND (   e.warranty_expiry BETWEEN CURDATE() AND CURDATE() + INTERVAL 60 DAY
        OR (e.warranty_expiry BETWEEN CURDATE() - INTERVAL 90 DAY AND CURDATE() - INTERVAL 1 DAY
            AND EXISTS (SELECT 1 FROM Failure_Reports f
                         WHERE f.equipment_id = e.equipment_id
                           AND f.report_status IN ('reported','assigned','in_progress'))));

-- Equipment health per laboratory.
CREATE OR REPLACE VIEW v_lab_health AS
SELECT l.lab_id, l.lab_name, l.department, l.building, l.room_number,
       u.name AS incharge_name,
       COUNT(e.equipment_id)                                  AS total_equipment,
       SUM(e.equipment_status = 'working')                    AS working,
       SUM(e.equipment_status = 'under_repair')               AS under_repair,
       SUM(e.equipment_status = 'out_of_service')             AS out_of_service,
       SUM(e.equipment_status = 'retired')                    AS retired,
       ROUND(100 * SUM(e.equipment_status = 'working')
             / NULLIF(SUM(e.equipment_status <> 'retired'), 0), 1) AS health_pct
  FROM Laboratories l
  LEFT JOIN Users u     ON u.user_id = l.incharge_id
  LEFT JOIN Equipment e ON e.lab_id = l.lab_id
 GROUP BY l.lab_id, l.lab_name, l.department, l.building, l.room_number, u.name;

-- Technician workload and performance.
CREATE OR REPLACE VIEW v_technician_workload AS
SELECT t.technician_id, t.name, t.specialization, t.technician_type,
       v.vendor_name,
       SUM(r.repair_id IS NOT NULL AND r.completion_date IS NULL) AS active_jobs,
       SUM(r.completion_date IS NOT NULL)                         AS completed_jobs,
       ROUND(AVG(CASE WHEN r.completion_date IS NOT NULL
                      THEN DATEDIFF(r.completion_date, r.start_date) END), 1) AS avg_repair_days,
       COALESCE(SUM(r.repair_cost), 0)                            AS service_charges
  FROM Technicians t
  LEFT JOIN Vendors v ON v.vendor_id = t.vendor_id
  LEFT JOIN Repairs r ON r.technician_id = t.technician_id
 GROUP BY t.technician_id, t.name, t.specialization, t.technician_type, v.vendor_name;

-- Spare-part consumption.
CREATE OR REPLACE VIEW v_part_consumption AS
SELECT sp.part_id, sp.part_name, sp.part_number, sp.unit_cost,
       COUNT(rp.repair_id)                         AS repairs_using,
       COALESCE(SUM(rp.quantity_used), 0)          AS quantity_used,
       COALESCE(SUM(rp.quantity_used), 0) * sp.unit_cost AS total_cost
  FROM Spare_Parts sp
  LEFT JOIN Repair_Parts rp ON rp.part_id = sp.part_id
 GROUP BY sp.part_id, sp.part_name, sp.part_number, sp.unit_cost;

-- Reliability by equipment model.
CREATE OR REPLACE VIEW v_model_reliability AS
SELECT e.manufacturer, e.model_number, e.category,
       COUNT(DISTINCT e.equipment_id)                                  AS units,
       COUNT(f.failure_id)                                             AS failures,
       ROUND(COUNT(f.failure_id) / COUNT(DISTINCT e.equipment_id), 2)  AS failures_per_unit,
       ROUND((SELECT AVG(rd.downtime_days) FROM v_repair_details rd
               WHERE rd.manufacturer = e.manufacturer
                 AND rd.model_number = e.model_number
                 AND rd.completion_date IS NOT NULL), 1)               AS mttr_days
  FROM Equipment e
  LEFT JOIN Failure_Reports f ON f.equipment_id = e.equipment_id
 GROUP BY e.manufacturer, e.model_number, e.category;
