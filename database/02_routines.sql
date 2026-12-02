-- =====================================================================
--  LabTrack  File 02 : stored functions, triggers, stored procedures
--  Run after 01_schema.sql. Uses DELIMITER, so run it with the mysql
--  client, MySQL Workbench, or scripts/setup_db.py (which understands
--  DELIMITER lines).
--
--  Session variables used by triggers:
--    @app_user_id     user performing the action (set by backend/procs)
--    @app_event_time  optional timestamp override (used only by seeding)
--    @audit_remark    one-shot remark passed from a Repairs trigger to
--                     the Failure_Reports audit trigger
-- =====================================================================

DROP FUNCTION  IF EXISTS fn_downtime_days;
DROP FUNCTION  IF EXISTS fn_failure_count;
DROP FUNCTION  IF EXISTS fn_warranty_state;
DROP FUNCTION  IF EXISTS fn_event_time;
DROP TRIGGER   IF EXISTS trg_fr_before_insert;
DROP TRIGGER   IF EXISTS trg_fr_after_insert;
DROP TRIGGER   IF EXISTS trg_fr_before_update;
DROP TRIGGER   IF EXISTS trg_fr_after_update;
DROP TRIGGER   IF EXISTS trg_repair_before_insert;
DROP TRIGGER   IF EXISTS trg_repair_after_insert;
DROP TRIGGER   IF EXISTS trg_repair_before_update;
DROP TRIGGER   IF EXISTS trg_repair_after_update;
DROP TRIGGER   IF EXISTS trg_equipment_before_update;
DROP PROCEDURE IF EXISTS sp_report_failure;
DROP PROCEDURE IF EXISTS sp_assign_failure;
DROP PROCEDURE IF EXISTS sp_start_repair;
DROP PROCEDURE IF EXISTS sp_complete_repair;
DROP PROCEDURE IF EXISTS sp_close_failure;
DROP PROCEDURE IF EXISTS sp_equipment_history;
DROP PROCEDURE IF EXISTS sp_warranty_alerts;
DROP PROCEDURE IF EXISTS sp_repeat_failures;
DROP PROCEDURE IF EXISTS sp_lab_health_report;

DELIMITER $$

-- ---------------------------------------------------------------------
-- Functions
-- ---------------------------------------------------------------------

-- Derived attribute downtime_days = completion_date - start_date.
-- For an unfinished repair, counts up to today.
CREATE FUNCTION fn_downtime_days(p_start DATE, p_end DATE)
RETURNS INT
NOT DETERMINISTIC NO SQL
BEGIN
    RETURN DATEDIFF(COALESCE(p_end, CURDATE()), p_start);
END$$

-- Failures logged against one piece of equipment in the last p_days days.
CREATE FUNCTION fn_failure_count(p_equipment_id INT UNSIGNED, p_days INT)
RETURNS INT
READS SQL DATA
BEGIN
    DECLARE v_count INT;
    SELECT COUNT(*) INTO v_count
      FROM Failure_Reports
     WHERE equipment_id = p_equipment_id
       AND reported_date >= CURDATE() - INTERVAL p_days DAY;
    RETURN v_count;
END$$

CREATE FUNCTION fn_warranty_state(p_expiry DATE)
RETURNS VARCHAR(20)
NOT DETERMINISTIC NO SQL
BEGIN
    IF p_expiry IS NULL THEN RETURN 'none';
    ELSEIF p_expiry < CURDATE() THEN RETURN 'expired';
    ELSEIF p_expiry <= CURDATE() + INTERVAL 60 DAY THEN RETURN 'expiring';
    END IF;
    RETURN 'active';
END$$

CREATE FUNCTION fn_event_time()
RETURNS DATETIME
NOT DETERMINISTIC NO SQL
BEGIN
    RETURN COALESCE(@app_event_time, NOW());
END$$

-- ---------------------------------------------------------------------
-- Triggers on Failure_Reports
-- ---------------------------------------------------------------------

-- Validate a new report: no reports on retired equipment, and no second
-- open report of the same failure type on the same equipment.
CREATE TRIGGER trg_fr_before_insert
BEFORE INSERT ON Failure_Reports
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(20);
    DECLARE v_dupes  INT;

    SELECT equipment_status INTO v_status
      FROM Equipment WHERE equipment_id = NEW.equipment_id;

    IF v_status = 'retired' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Cannot report a failure on retired equipment';
    END IF;

    SELECT COUNT(*) INTO v_dupes
      FROM Failure_Reports
     WHERE equipment_id = NEW.equipment_id
       AND failure_type = NEW.failure_type
       AND report_status IN ('reported','assigned','in_progress');

    IF v_dupes > 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'An open report of this failure type already exists for this equipment';
    END IF;

    IF NEW.reported_date IS NULL THEN
        SET NEW.reported_date = CURDATE();
    END IF;
END$$

-- Audit the report; critical faults take the equipment out of service.
CREATE TRIGGER trg_fr_after_insert
AFTER INSERT ON Failure_Reports
FOR EACH ROW
BEGIN
    INSERT INTO Failure_Audit (failure_id, action, old_value, new_value,
                               performed_by, performed_at, remarks)
    VALUES (NEW.failure_id, 'reported', NULL, NEW.report_status,
            NEW.reported_by, fn_event_time(),
            CONCAT('Severity: ', NEW.severity, ', type: ', NEW.failure_type));

    IF NEW.severity = 'critical' THEN
        UPDATE Equipment
           SET equipment_status = 'out_of_service'
         WHERE equipment_id = NEW.equipment_id
           AND equipment_status = 'working';
    END IF;
END$$

-- Enforce the report life cycle.
CREATE TRIGGER trg_fr_before_update
BEFORE UPDATE ON Failure_Reports
FOR EACH ROW
BEGIN
    IF OLD.report_status = 'closed' AND NEW.report_status <> 'closed' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A closed failure report cannot be reopened';
    END IF;

    IF NEW.report_status = 'closed' AND OLD.report_status IN ('assigned','in_progress') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Finish the active repair before closing this report';
    END IF;

    IF NEW.equipment_id <> OLD.equipment_id OR NEW.reported_by <> OLD.reported_by THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Equipment and reporter of a failure report are immutable';
    END IF;
END$$

-- Audit every status / severity change.
CREATE TRIGGER trg_fr_after_update
AFTER UPDATE ON Failure_Reports
FOR EACH ROW
BEGIN
    IF NEW.report_status <> OLD.report_status THEN
        INSERT INTO Failure_Audit (failure_id, action, old_value, new_value,
                                   performed_by, performed_at, remarks)
        VALUES (NEW.failure_id,
                CASE NEW.report_status
                     WHEN 'assigned' THEN 'assigned'
                     WHEN 'closed'   THEN 'closed'
                     ELSE 'status_changed' END,
                OLD.report_status, NEW.report_status,
                @app_user_id, fn_event_time(), @audit_remark);
        SET @audit_remark = NULL;
    END IF;

    IF NEW.severity <> OLD.severity THEN
        INSERT INTO Failure_Audit (failure_id, action, old_value, new_value,
                                   performed_by, performed_at, remarks)
        VALUES (NEW.failure_id, 'severity_changed', OLD.severity, NEW.severity,
                @app_user_id, fn_event_time(), NULL);
    END IF;
END$$

-- ---------------------------------------------------------------------
-- Triggers on Repairs
-- ---------------------------------------------------------------------

-- A repair can only be opened on an unresolved report, one at a time.
CREATE TRIGGER trg_repair_before_insert
BEFORE INSERT ON Repairs
FOR EACH ROW
BEGIN
    DECLARE v_status  VARCHAR(20);
    DECLARE v_active  INT;

    SELECT report_status INTO v_status
      FROM Failure_Reports WHERE failure_id = NEW.failure_id;

    IF v_status IN ('resolved','closed') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Cannot assign a repair to a resolved or closed report';
    END IF;

    SELECT COUNT(*) INTO v_active
      FROM Repairs
     WHERE failure_id = NEW.failure_id AND completion_date IS NULL;

    IF v_active > 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'This report already has an active repair';
    END IF;

    IF NEW.start_date IS NULL THEN
        SET NEW.start_date = CURDATE();
    END IF;
END$$

-- Assignment: report becomes 'assigned', equipment 'under_repair'.
CREATE TRIGGER trg_repair_after_insert
AFTER INSERT ON Repairs
FOR EACH ROW
BEGIN
    DECLARE v_tech VARCHAR(140);

    SELECT CONCAT(t.name, ' (', t.technician_type,
                  IFNULL(CONCAT(', ', v.vendor_name), ''), ')')
      INTO v_tech
      FROM Technicians t LEFT JOIN Vendors v ON v.vendor_id = t.vendor_id
     WHERE t.technician_id = NEW.technician_id;

    SET @audit_remark = CONCAT('Assigned to ', v_tech, ', repair #', NEW.repair_id);

    UPDATE Failure_Reports
       SET report_status = 'assigned'
     WHERE failure_id = NEW.failure_id;

    UPDATE Equipment e
      JOIN Failure_Reports f ON f.equipment_id = e.equipment_id
       SET e.equipment_status = 'under_repair'
     WHERE f.failure_id = NEW.failure_id
       AND e.equipment_status <> 'retired';
END$$

CREATE TRIGGER trg_repair_before_update
BEFORE UPDATE ON Repairs
FOR EACH ROW
BEGIN
    IF OLD.completion_date IS NOT NULL AND NEW.completion_date IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A completed repair cannot be reopened';
    END IF;
    IF NEW.failure_id <> OLD.failure_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A repair cannot be moved to another failure report';
    END IF;
END$$

-- Completion drives both the report status and the equipment status.
CREATE TRIGGER trg_repair_after_update
AFTER UPDATE ON Repairs
FOR EACH ROW
BEGIN
    DECLARE v_equipment INT UNSIGNED;
    DECLARE v_other_open INT;

    IF OLD.completion_date IS NULL AND NEW.completion_date IS NOT NULL THEN

        SELECT equipment_id INTO v_equipment
          FROM Failure_Reports WHERE failure_id = NEW.failure_id;

        INSERT INTO Failure_Audit (failure_id, action, old_value, new_value,
                                   performed_by, performed_at, remarks)
        VALUES (NEW.failure_id, 'repair_completed', 'pending', NEW.repair_outcome,
                @app_user_id, fn_event_time(),
                CONCAT('Repair #', NEW.repair_id, ' finished in ',
                       fn_downtime_days(NEW.start_date, NEW.completion_date), ' day(s)'));

        SET @audit_remark = CONCAT('Outcome of repair #', NEW.repair_id, ': ', NEW.repair_outcome);

        IF NEW.repair_outcome = 'partially_repaired' THEN
            UPDATE Failure_Reports SET report_status = 'in_progress'
             WHERE failure_id = NEW.failure_id;
        ELSE
            UPDATE Failure_Reports SET report_status = 'resolved'
             WHERE failure_id = NEW.failure_id;
        END IF;
        SET @audit_remark = NULL;

        IF NEW.repair_outcome = 'not_repairable' THEN
            UPDATE Equipment SET equipment_status = 'out_of_service'
             WHERE equipment_id = v_equipment AND equipment_status <> 'retired';
        ELSEIF NEW.repair_outcome IN ('repaired','replaced') THEN
            SELECT COUNT(*) INTO v_other_open
              FROM Failure_Reports
             WHERE equipment_id = v_equipment
               AND failure_id <> NEW.failure_id
               AND report_status IN ('reported','assigned','in_progress');
            IF v_other_open = 0 THEN
                UPDATE Equipment SET equipment_status = 'working'
                 WHERE equipment_id = v_equipment AND equipment_status <> 'retired';
            END IF;
        END IF;
    END IF;
END$$

-- Retirement is final.
CREATE TRIGGER trg_equipment_before_update
BEFORE UPDATE ON Equipment
FOR EACH ROW
BEGIN
    IF OLD.equipment_status = 'retired' AND NEW.equipment_status <> 'retired' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Retired equipment cannot be returned to service';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- Stored procedures : workflow (each runs as one transaction)
-- ---------------------------------------------------------------------

CREATE PROCEDURE sp_report_failure(
    IN  p_equipment_id INT UNSIGNED,
    IN  p_user_id      INT UNSIGNED,
    IN  p_failure_type VARCHAR(20),
    IN  p_description  TEXT,
    IN  p_severity     VARCHAR(10),
    OUT p_failure_id   INT UNSIGNED)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    START TRANSACTION;
        SET @app_user_id = p_user_id;
        INSERT INTO Failure_Reports (equipment_id, reported_by, reported_date,
                                     failure_type, description, severity)
        VALUES (p_equipment_id, p_user_id, CURDATE(),
                p_failure_type, p_description, p_severity);
        SET p_failure_id = LAST_INSERT_ID();
    COMMIT;
END$$

CREATE PROCEDURE sp_assign_failure(
    IN  p_failure_id    INT UNSIGNED,
    IN  p_technician_id INT UNSIGNED,
    IN  p_by_user       INT UNSIGNED,
    OUT p_repair_id     INT UNSIGNED)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    START TRANSACTION;
        SET @app_user_id = p_by_user;
        INSERT INTO Repairs (failure_id, technician_id, start_date)
        VALUES (p_failure_id, p_technician_id, CURDATE());
        SET p_repair_id = LAST_INSERT_ID();
    COMMIT;
END$$

CREATE PROCEDURE sp_start_repair(
    IN p_repair_id INT UNSIGNED,
    IN p_by_user   INT UNSIGNED)
BEGIN
    DECLARE v_failure INT UNSIGNED;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    START TRANSACTION;
        SET @app_user_id = p_by_user;
        SELECT failure_id INTO v_failure FROM Repairs
         WHERE repair_id = p_repair_id AND completion_date IS NULL FOR UPDATE;
        IF v_failure IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Repair not found or already completed';
        END IF;
        SET @audit_remark = CONCAT('Work started on repair #', p_repair_id);
        UPDATE Failure_Reports SET report_status = 'in_progress'
         WHERE failure_id = v_failure AND report_status = 'assigned';
        SET @audit_remark = NULL;
    COMMIT;
END$$

CREATE PROCEDURE sp_complete_repair(
    IN p_repair_id   INT UNSIGNED,
    IN p_outcome     VARCHAR(20),
    IN p_action      TEXT,
    IN p_cost        DECIMAL(10,2),
    IN p_completed   DATE,
    IN p_by_user     INT UNSIGNED)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF p_outcome = 'pending' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Choose a final repair outcome';
    END IF;
    START TRANSACTION;
        SET @app_user_id = p_by_user;
        UPDATE Repairs
           SET completion_date = COALESCE(p_completed, CURDATE()),
               repair_outcome  = p_outcome,
               action_taken    = p_action,
               repair_cost     = p_cost
         WHERE repair_id = p_repair_id AND completion_date IS NULL;
        IF ROW_COUNT() = 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Repair not found or already completed';
        END IF;
    COMMIT;
END$$

CREATE PROCEDURE sp_close_failure(
    IN p_failure_id INT UNSIGNED,
    IN p_by_user    INT UNSIGNED,
    IN p_remarks    VARCHAR(255))
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    START TRANSACTION;
        SET @app_user_id = p_by_user;
        SET @audit_remark = p_remarks;
        UPDATE Failure_Reports SET report_status = 'closed'
         WHERE failure_id = p_failure_id;
        SET @audit_remark = NULL;
    COMMIT;
END$$

-- ---------------------------------------------------------------------
-- Stored procedures : reports
-- ---------------------------------------------------------------------

-- Full repair history of one item (SRS 4.6).
CREATE PROCEDURE sp_equipment_history(IN p_equipment_id INT UNSIGNED)
BEGIN
    SELECT f.failure_id, f.reported_date, f.failure_type, f.severity,
           f.report_status, r.repair_id, t.name AS technician,
           r.start_date, r.completion_date,
           fn_downtime_days(r.start_date, r.completion_date) AS downtime_days,
           r.repair_outcome, r.repair_cost,
           COALESCE(SUM(rp.quantity_used * sp.unit_cost), 0) AS parts_cost
      FROM Failure_Reports f
      LEFT JOIN Repairs      r  ON r.failure_id = f.failure_id
      LEFT JOIN Technicians  t  ON t.technician_id = r.technician_id
      LEFT JOIN Repair_Parts rp ON rp.repair_id = r.repair_id
      LEFT JOIN Spare_Parts  sp ON sp.part_id = rp.part_id
     WHERE f.equipment_id = p_equipment_id
     GROUP BY f.failure_id, r.repair_id
     ORDER BY f.reported_date DESC, r.start_date DESC;
END$$

CREATE PROCEDURE sp_warranty_alerts(IN p_within_days INT)
BEGIN
    SELECT e.equipment_id, e.equipment_name, e.serial_number, l.lab_name,
           e.warranty_expiry,
           DATEDIFF(e.warranty_expiry, CURDATE()) AS days_left
      FROM Equipment e JOIN Laboratories l ON l.lab_id = e.lab_id
     WHERE e.equipment_status <> 'retired'
       AND e.warranty_expiry BETWEEN CURDATE() AND CURDATE() + INTERVAL p_within_days DAY
     ORDER BY e.warranty_expiry;
END$$

CREATE PROCEDURE sp_repeat_failures(IN p_window_days INT, IN p_min_count INT)
BEGIN
    SELECT e.equipment_id, e.equipment_name, e.model_number, l.lab_name,
           COUNT(*) AS failures_in_window,
           GROUP_CONCAT(DISTINCT f.failure_type ORDER BY f.failure_type) AS failure_types,
           MAX(f.reported_date) AS last_failure
      FROM Failure_Reports f
      JOIN Equipment e    ON e.equipment_id = f.equipment_id
      JOIN Laboratories l ON l.lab_id = e.lab_id
     WHERE f.reported_date >= CURDATE() - INTERVAL p_window_days DAY
       AND e.equipment_status <> 'retired'
     GROUP BY e.equipment_id, e.equipment_name, e.model_number, l.lab_name
    HAVING COUNT(*) >= p_min_count
     ORDER BY failures_in_window DESC, last_failure DESC;
END$$

-- Uses a cursor to build a per-lab summary in a temporary table.
CREATE PROCEDURE sp_lab_health_report()
BEGIN
    DECLARE v_done  INT DEFAULT 0;
    DECLARE v_lab   INT UNSIGNED;
    DECLARE v_name  VARCHAR(100);
    DECLARE cur_labs CURSOR FOR SELECT lab_id, lab_name FROM Laboratories ORDER BY lab_name;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    DROP TEMPORARY TABLE IF EXISTS tmp_lab_health;
    CREATE TEMPORARY TABLE tmp_lab_health (
        lab_id INT UNSIGNED PRIMARY KEY, lab_name VARCHAR(100),
        in_service INT, working INT, health_pct DECIMAL(5,1),
        failures_12m INT, cost_12m DECIMAL(12,2));

    OPEN cur_labs;
    lab_loop: LOOP
        FETCH cur_labs INTO v_lab, v_name;
        IF v_done = 1 THEN LEAVE lab_loop; END IF;

        INSERT INTO tmp_lab_health
        SELECT v_lab, v_name,
               SUM(e.equipment_status <> 'retired'),
               SUM(e.equipment_status = 'working'),
               ROUND(100 * SUM(e.equipment_status = 'working')
                         / NULLIF(SUM(e.equipment_status <> 'retired'), 0), 1),
               (SELECT COUNT(*) FROM Failure_Reports f
                  JOIN Equipment e2 ON e2.equipment_id = f.equipment_id
                 WHERE e2.lab_id = v_lab
                   AND f.reported_date >= CURDATE() - INTERVAL 12 MONTH),
               (SELECT COALESCE(SUM(r.repair_cost), 0) FROM Repairs r
                  JOIN Failure_Reports f ON f.failure_id = r.failure_id
                  JOIN Equipment e3 ON e3.equipment_id = f.equipment_id
                 WHERE e3.lab_id = v_lab
                   AND r.start_date >= CURDATE() - INTERVAL 12 MONTH)
          FROM Equipment e
         WHERE e.lab_id = v_lab;
    END LOOP;
    CLOSE cur_labs;

    SELECT * FROM tmp_lab_health ORDER BY health_pct;
    DROP TEMPORARY TABLE tmp_lab_health;
END$$

DELIMITER ;
