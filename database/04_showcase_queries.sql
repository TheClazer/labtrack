-- =====================================================================
--  LabTrack  File 04 : showcase queries (for the report / viva)
--  Each "-- Qn: title" block is also runnable from the app's Query Lab.
-- =====================================================================

-- Q1: Equipment inventory per laboratory and status
-- topic: GROUP BY, conditional aggregation, JOIN
SELECT l.lab_name,
       COUNT(*)                                AS total,
       SUM(e.equipment_status = 'working')     AS working,
       SUM(e.equipment_status = 'under_repair') AS under_repair,
       SUM(e.equipment_status = 'out_of_service') AS out_of_service,
       SUM(e.equipment_status = 'retired')     AS retired
  FROM Laboratories l
  JOIN Equipment e ON e.lab_id = l.lab_id
 GROUP BY l.lab_name
 ORDER BY total DESC;

-- Q2: Open failure reports with reporter and current technician
-- topic: multi-table JOIN, LEFT JOIN, view
SELECT failure_id, reported_date, lab_name, equipment_name, severity, report_status,
       reporter_name, current_technician, current_vendor
  FROM v_open_failures
 ORDER BY FIELD(severity,'critical','high','medium','low'), reported_date;

-- Q3: Top 10 equipment by number of failures
-- topic: aggregation, ORDER BY, LIMIT
SELECT e.equipment_id, e.equipment_name, e.serial_number, l.lab_name, COUNT(f.failure_id) AS failures
  FROM Equipment e
  JOIN Laboratories l ON l.lab_id = e.lab_id
  JOIN Failure_Reports f ON f.equipment_id = e.equipment_id
 GROUP BY e.equipment_id, e.equipment_name, e.serial_number, l.lab_name
 ORDER BY failures DESC
 LIMIT 10;

-- Q4: Mean time between failures per equipment (window function LAG)
-- topic: window functions, CTE
WITH gaps AS (
    SELECT equipment_id, reported_date,
           DATEDIFF(reported_date, LAG(reported_date) OVER (PARTITION BY equipment_id ORDER BY reported_date)) AS gap_days
      FROM Failure_Reports
)
SELECT e.equipment_name, e.model_number, l.lab_name,
       COUNT(g.gap_days) + 1          AS failures,
       ROUND(AVG(g.gap_days), 1)      AS mtbf_days,
       MIN(g.gap_days)                AS shortest_gap
  FROM gaps g
  JOIN Equipment e    ON e.equipment_id = g.equipment_id
  JOIN Laboratories l ON l.lab_id = e.lab_id
 WHERE g.gap_days IS NOT NULL
 GROUP BY e.equipment_id, e.equipment_name, e.model_number, l.lab_name
HAVING failures >= 3
 ORDER BY mtbf_days
 LIMIT 15;

-- Q5: Mean time to repair by laboratory (derived downtime_days)
-- topic: derived attribute, stored function, AVG
SELECT lab_name,
       COUNT(*)                     AS completed_repairs,
       ROUND(AVG(downtime_days), 1) AS mttr_days,
       MAX(downtime_days)           AS longest_repair_days
  FROM v_repair_details
 WHERE completion_date IS NOT NULL
 GROUP BY lab_name
 ORDER BY mttr_days DESC;

-- Q6: Monthly repair spend (service + parts) for the last 12 months
-- topic: date functions, GROUP BY expression, ROLLUP
SELECT COALESCE(month, 'TOTAL') AS month,
       SUM(repair_cost) AS service_charges,
       SUM(parts_cost)  AS parts_cost,
       SUM(total_cost)  AS total_cost
  FROM (SELECT DATE_FORMAT(start_date, '%Y-%m') AS month, repair_cost, parts_cost, total_cost
          FROM v_repair_details
         WHERE start_date >= CURDATE() - INTERVAL 12 MONTH) m
 GROUP BY month WITH ROLLUP;

-- Q7: Spare parts not used in any repair in the last 6 months
-- topic: NOT EXISTS (anti-join)
SELECT sp.part_number, sp.part_name, sp.unit_cost
  FROM Spare_Parts sp
 WHERE NOT EXISTS (SELECT 1 FROM Repair_Parts rp
                     JOIN Repairs r ON r.repair_id = rp.repair_id
                    WHERE rp.part_id = sp.part_id
                      AND r.start_date >= CURDATE() - INTERVAL 6 MONTH)
 ORDER BY sp.unit_cost DESC;

-- Q8: Technicians whose average repair time beats the overall average
-- topic: correlated subquery vs scalar subquery
SELECT t.name, t.technician_type, COALESCE(v.vendor_name, 'In-house') AS employer,
       ROUND(AVG(DATEDIFF(r.completion_date, r.start_date)), 1) AS avg_days,
       COUNT(*) AS jobs
  FROM Technicians t
  JOIN Repairs r      ON r.technician_id = t.technician_id AND r.completion_date IS NOT NULL
  LEFT JOIN Vendors v ON v.vendor_id = t.vendor_id
 GROUP BY t.technician_id, t.name, t.technician_type, v.vendor_name
HAVING avg_days < (SELECT AVG(DATEDIFF(completion_date, start_date)) FROM Repairs WHERE completion_date IS NOT NULL)
 ORDER BY avg_days;

-- Q9: Internal vs external technicians: speed and cost
-- topic: GROUP BY on enum, CASE
SELECT t.technician_type,
       COUNT(*)                         AS repairs,
       ROUND(AVG(rd.downtime_days), 1)  AS avg_downtime_days,
       ROUND(AVG(rd.total_cost), 0)     AS avg_total_cost,
       SUM(rd.repair_outcome = 'not_repairable') AS not_repairable
  FROM v_repair_details rd
  JOIN Technicians t ON t.technician_id = rd.technician_id
 WHERE rd.completion_date IS NOT NULL
 GROUP BY t.technician_type;

-- Q10: Failure types per equipment category (pivot)
-- topic: pivot with SUM(CASE ...)
SELECT e.category,
       SUM(f.failure_type = 'electrical')   AS electrical,
       SUM(f.failure_type = 'power_supply') AS power_supply,
       SUM(f.failure_type = 'display')      AS display,
       SUM(f.failure_type = 'software')     AS software,
       SUM(f.failure_type = 'mechanical')   AS mechanical,
       SUM(f.failure_type = 'calibration')  AS calibration,
       SUM(f.failure_type = 'network')      AS network,
       SUM(f.failure_type = 'overheating')  AS overheating,
       COUNT(*)                             AS total
  FROM Failure_Reports f
  JOIN Equipment e ON e.equipment_id = f.equipment_id
 GROUP BY e.category
 ORDER BY total DESC;

-- Q11: Repeated-failure alerts (view)
-- topic: view with HAVING and correlated subquery
SELECT * FROM v_repeat_failure_alerts ORDER BY failures_365d DESC;

-- Q12: Warranty alerts (view)
-- topic: date arithmetic, EXISTS
SELECT * FROM v_warranty_alerts ORDER BY days_left;

-- Q13: Equipment that failed again within 30 days of a repair
-- topic: self-join
SELECT e.equipment_name, e.serial_number, f1.failure_id AS first_failure, r.completion_date AS repaired_on,
       f2.failure_id AS next_failure, f2.reported_date AS failed_again_on,
       DATEDIFF(f2.reported_date, r.completion_date) AS days_later
  FROM Failure_Reports f1
  JOIN Repairs r          ON r.failure_id = f1.failure_id AND r.completion_date IS NOT NULL
  JOIN Failure_Reports f2 ON f2.equipment_id = f1.equipment_id
                         AND f2.reported_date > r.completion_date
                         AND f2.reported_date <= r.completion_date + INTERVAL 30 DAY
  JOIN Equipment e        ON e.equipment_id = f1.equipment_id
 ORDER BY days_later;

-- Q14: Audit trail: who reported, assigned and closed each failure
-- topic: trigger-maintained table, conditional aggregation
SELECT a.failure_id,
       MAX(CASE WHEN a.action = 'reported' THEN u.name END) AS reported_by,
       MAX(CASE WHEN a.action = 'assigned' THEN u.name END) AS assigned_by,
       MAX(CASE WHEN a.action = 'closed'   THEN u.name END) AS closed_by,
       MIN(a.performed_at) AS opened_at,
       MAX(CASE WHEN a.action = 'closed' THEN a.performed_at END) AS closed_at
  FROM Failure_Audit a
  LEFT JOIN Users u ON u.user_id = a.performed_by
 GROUP BY a.failure_id
 ORDER BY a.failure_id DESC
 LIMIT 25;

-- Q15: Labs ranked by repair spend in the last 12 months
-- topic: window function RANK()
SELECT lab_name, SUM(total_cost) AS spend,
       RANK() OVER (ORDER BY SUM(total_cost) DESC) AS spend_rank
  FROM v_repair_details
 WHERE start_date >= CURDATE() - INTERVAL 12 MONTH
 GROUP BY lab_name;

-- Q16: Lab health report (stored procedure with cursor)
-- topic: stored procedure, cursor, temporary table
CALL sp_lab_health_report();

-- Q17: Full repair history of equipment #1 (stored procedure)
-- topic: stored procedure with parameter
CALL sp_equipment_history(1);

-- Q18: Models with more failures per unit than the fleet average
-- topic: nested aggregate subquery
SELECT manufacturer, model_number, units, failures, failures_per_unit, mttr_days
  FROM v_model_reliability
 WHERE failures_per_unit > (SELECT SUM(failures) / SUM(units) FROM v_model_reliability)
 ORDER BY failures_per_unit DESC;

-- Q19: Most active reporters per role (and lab users who never filed a report)
-- topic: LEFT JOIN with IS NULL, window function ROW_NUMBER
SELECT * FROM (
    SELECT u.name, u.role, u.department, COUNT(f.failure_id) AS reports,
           ROW_NUMBER() OVER (PARTITION BY u.role ORDER BY COUNT(f.failure_id) DESC, u.name) AS rank_in_role
      FROM Users u
      LEFT JOIN Failure_Reports f ON f.reported_by = u.user_id
     WHERE u.role IN ('student','faculty','lab_assistant')
     GROUP BY u.user_id, u.name, u.role, u.department
) ranked
 WHERE rank_in_role <= 3 OR reports = 0
 ORDER BY role, reports DESC;

-- Q20: Full-text search over failure descriptions
-- topic: FULLTEXT index, MATCH ... AGAINST
SELECT failure_id, reported_date, description,
       ROUND(MATCH(description) AGAINST ('overheating fan noise' IN NATURAL LANGUAGE MODE), 3) AS relevance
  FROM Failure_Reports
 WHERE MATCH(description) AGAINST ('overheating fan noise' IN NATURAL LANGUAGE MODE)
 ORDER BY relevance DESC
 LIMIT 10;

-- ---------------------------------------------------------------------
-- Not runnable from the Query Lab (they change data). Try them in Workbench.
-- ---------------------------------------------------------------------
-- Trigger demo: reporting on retired equipment is rejected
--   INSERT INTO Failure_Reports (equipment_id, reported_by, reported_date, failure_type, description, severity)
--   SELECT equipment_id, 1, CURDATE(), 'other', 'Testing the retired-equipment trigger', 'low'
--     FROM Equipment WHERE equipment_status = 'retired' LIMIT 1;
--   -> ERROR 1644: Cannot report a failure on retired equipment
--
-- Workflow through procedures (each one is a transaction):
--   CALL sp_report_failure(5, 1, 'display', 'Monitor flickering and goes blank', 'medium', @fid);
--   CALL sp_assign_failure(@fid, 1, 1, @rid);
--   CALL sp_start_repair(@rid, 1);
--   CALL sp_complete_repair(@rid, 'repaired', 'Replaced HDMI cable', 150, CURDATE(), 1);
--   CALL sp_close_failure(@fid, 1, 'Verified');
--   SELECT * FROM Failure_Audit WHERE failure_id = @fid;
