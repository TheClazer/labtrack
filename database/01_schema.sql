-- =====================================================================
--  LabTrack : Laboratory Equipment Failure and Repair Information System
--  File 01  : Tables, keys, constraints and indexes (MySQL 8.x)
--
--  Mirrors the relational schema in the SRS exactly. Columns marked
--  [EXT] are extensions needed to meet requirements the SRS lists
--  (login, technician accounts, audit trail); see README "Schema notes".
--  All relations are in 3NF. downtime_days is derived, never stored.
-- =====================================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS Failure_Audit;
DROP TABLE IF EXISTS Repair_Parts;
DROP TABLE IF EXISTS Spare_Parts;
DROP TABLE IF EXISTS Repairs;
DROP TABLE IF EXISTS Technicians;
DROP TABLE IF EXISTS Vendors;
DROP TABLE IF EXISTS Failure_Reports;
DROP TABLE IF EXISTS Equipment;
DROP TABLE IF EXISTS Laboratories;
DROP TABLE IF EXISTS Users;

SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- Users : students, faculty, lab assistants (= "lab users"),
--         technicians, lab incharges and administrators
-- ---------------------------------------------------------------------
CREATE TABLE Users (
    user_id        INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    name           VARCHAR(100)     NOT NULL,
    email          VARCHAR(120)     NOT NULL,
    department     VARCHAR(80)      NULL,
    role           ENUM('student','faculty','lab_assistant',
                        'technician','incharge','admin') NOT NULL DEFAULT 'student',
    password_hash  VARCHAR(255)     NOT NULL,                      -- [EXT] login
    created_at     TIMESTAMP        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_users        PRIMARY KEY (user_id),
    CONSTRAINT uq_users_email  UNIQUE (email),
    CONSTRAINT ck_users_email  CHECK (email LIKE '%_@_%._%')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Laboratories  (User 1 --MANAGES-- N Laboratory, partial)
-- ---------------------------------------------------------------------
CREATE TABLE Laboratories (
    lab_id         INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    lab_name       VARCHAR(100)     NOT NULL,
    department     VARCHAR(80)      NOT NULL,
    building       VARCHAR(60)      NOT NULL,
    room_number    VARCHAR(20)      NOT NULL,
    incharge_id    INT UNSIGNED     NULL,
    CONSTRAINT pk_labs           PRIMARY KEY (lab_id),
    CONSTRAINT uq_labs_name      UNIQUE (lab_name),
    CONSTRAINT uq_labs_room      UNIQUE (building, room_number),
    CONSTRAINT fk_labs_incharge  FOREIGN KEY (incharge_id)
        REFERENCES Users (user_id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Equipment  (Laboratory 1 --HAS-- N Equipment, total on Equipment)
-- ---------------------------------------------------------------------
CREATE TABLE Equipment (
    equipment_id      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    lab_id            INT UNSIGNED  NOT NULL,
    equipment_name    VARCHAR(120)  NOT NULL,
    category          VARCHAR(50)   NOT NULL,
    manufacturer      VARCHAR(80)   NOT NULL,
    model_number      VARCHAR(60)   NOT NULL,
    serial_number     VARCHAR(60)   NOT NULL,
    purchase_date     DATE          NOT NULL,
    warranty_expiry   DATE          NULL,
    equipment_status  ENUM('working','under_repair','out_of_service','retired')
                                    NOT NULL DEFAULT 'working',
    CONSTRAINT pk_equipment         PRIMARY KEY (equipment_id),
    CONSTRAINT uq_equipment_serial  UNIQUE (serial_number),
    CONSTRAINT ck_equipment_warranty CHECK (warranty_expiry IS NULL OR warranty_expiry >= purchase_date),
    CONSTRAINT fk_equipment_lab     FOREIGN KEY (lab_id)
        REFERENCES Laboratories (lab_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Failure_Reports  (Equipment 1 --EXPERIENCES-- N, total on report)
--                  (User 1 --REPORTS-- N)
-- ---------------------------------------------------------------------
CREATE TABLE Failure_Reports (
    failure_id     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    equipment_id   INT UNSIGNED  NOT NULL,
    reported_by    INT UNSIGNED  NOT NULL,
    reported_date  DATE          NOT NULL,
    failure_type   ENUM('electrical','mechanical','software','display',
                        'network','power_supply','calibration','overheating',
                        'physical_damage','other') NOT NULL DEFAULT 'other',
    description    TEXT          NOT NULL,
    severity       ENUM('low','medium','high','critical') NOT NULL DEFAULT 'medium',
    report_status  ENUM('reported','assigned','in_progress','resolved','closed')
                                 NOT NULL DEFAULT 'reported',
    CONSTRAINT pk_failures            PRIMARY KEY (failure_id),
    CONSTRAINT ck_failures_desc       CHECK (CHAR_LENGTH(description) >= 10),
    CONSTRAINT fk_failures_equipment  FOREIGN KEY (equipment_id)
        REFERENCES Equipment (equipment_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_failures_reporter   FOREIGN KEY (reported_by)
        REFERENCES Users (user_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Vendors
-- ---------------------------------------------------------------------
CREATE TABLE Vendors (
    vendor_id       INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    vendor_name     VARCHAR(120)  NOT NULL,
    contact_email   VARCHAR(120)  NOT NULL,
    contact_number  VARCHAR(20)   NOT NULL,
    address         VARCHAR(255)  NULL,
    CONSTRAINT pk_vendors        PRIMARY KEY (vendor_id),
    CONSTRAINT uq_vendors_name   UNIQUE (vendor_name),
    CONSTRAINT ck_vendors_phone  CHECK (contact_number REGEXP '^[+0-9 -]{7,20}$')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Technicians  (Vendor 1 --EMPLOYS-- N, partial; vendor_id NULL = internal)
-- ---------------------------------------------------------------------
CREATE TABLE Technicians (
    technician_id    INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    name             VARCHAR(100)  NOT NULL,
    specialization   VARCHAR(80)   NOT NULL,
    contact_number   VARCHAR(20)   NOT NULL,
    technician_type  ENUM('internal','external') NOT NULL,
    vendor_id        INT UNSIGNED  NULL,
    user_id          INT UNSIGNED  NULL,                            -- [EXT] login account
    CONSTRAINT pk_technicians        PRIMARY KEY (technician_id),
    CONSTRAINT uq_technicians_user   UNIQUE (user_id),
    -- internal technicians have no vendor; external ones must have one
    CONSTRAINT ck_technicians_vendor CHECK (
        (technician_type = 'internal' AND vendor_id IS NULL) OR
        (technician_type = 'external' AND vendor_id IS NOT NULL)),
    -- (MySQL forbids referential actions on a column used in a CHECK,
    --  so this FK uses the default NO ACTION / RESTRICT behaviour.)
    CONSTRAINT fk_technicians_vendor FOREIGN KEY (vendor_id)
        REFERENCES Vendors (vendor_id),
    CONSTRAINT fk_technicians_user   FOREIGN KEY (user_id)
        REFERENCES Users (user_id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Repairs  (Failure Report 1 --RESOLVED_BY-- N, total on Repair)
--          (Technician 1 --PERFORMS-- N, total on Repair)
-- repair_cost = service / labour charge; parts cost comes from Repair_Parts
-- ---------------------------------------------------------------------
CREATE TABLE Repairs (
    repair_id        INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    failure_id       INT UNSIGNED   NOT NULL,
    technician_id    INT UNSIGNED   NOT NULL,
    start_date       DATE           NOT NULL,
    completion_date  DATE           NULL,
    action_taken     TEXT           NULL,
    repair_cost      DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
    repair_outcome   ENUM('pending','repaired','replaced','partially_repaired','not_repairable')
                                    NOT NULL DEFAULT 'pending',
    CONSTRAINT pk_repairs          PRIMARY KEY (repair_id),
    CONSTRAINT ck_repairs_dates    CHECK (completion_date IS NULL OR completion_date >= start_date),
    CONSTRAINT ck_repairs_cost     CHECK (repair_cost >= 0),
    CONSTRAINT ck_repairs_outcome  CHECK (
        (completion_date IS NULL AND repair_outcome = 'pending') OR
        (completion_date IS NOT NULL AND repair_outcome <> 'pending')),
    CONSTRAINT fk_repairs_failure  FOREIGN KEY (failure_id)
        REFERENCES Failure_Reports (failure_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_repairs_tech     FOREIGN KEY (technician_id)
        REFERENCES Technicians (technician_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Spare_Parts
-- ---------------------------------------------------------------------
CREATE TABLE Spare_Parts (
    part_id      INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    part_name    VARCHAR(100)   NOT NULL,
    part_number  VARCHAR(50)    NOT NULL,
    unit_cost    DECIMAL(10,2)  NOT NULL,
    CONSTRAINT pk_parts         PRIMARY KEY (part_id),
    CONSTRAINT uq_parts_number  UNIQUE (part_number),
    CONSTRAINT ck_parts_cost    CHECK (unit_cost >= 0)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Repair_Parts  (Repair M --USES-- N Spare Part, attribute quantity_used)
-- ---------------------------------------------------------------------
CREATE TABLE Repair_Parts (
    repair_id      INT UNSIGNED       NOT NULL,
    part_id        INT UNSIGNED       NOT NULL,
    quantity_used  SMALLINT UNSIGNED  NOT NULL DEFAULT 1,
    CONSTRAINT pk_repair_parts   PRIMARY KEY (repair_id, part_id),
    CONSTRAINT ck_repair_parts_q CHECK (quantity_used > 0),
    CONSTRAINT fk_rp_repair      FOREIGN KEY (repair_id)
        REFERENCES Repairs (repair_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_rp_part        FOREIGN KEY (part_id)
        REFERENCES Spare_Parts (part_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- [EXT] Failure_Audit : who reported, assigned, changed and closed each
-- failure (SRS 4.4). Filled only by triggers; the application never
-- writes here directly. performed_by comes from session variable
-- @app_user_id, which the backend sets on every write.
-- ---------------------------------------------------------------------
CREATE TABLE Failure_Audit (
    audit_id      BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT,
    failure_id    INT UNSIGNED     NOT NULL,
    action        ENUM('reported','assigned','status_changed','repair_completed',
                       'closed','severity_changed') NOT NULL,
    old_value     VARCHAR(40)      NULL,
    new_value     VARCHAR(40)      NULL,
    performed_by  INT UNSIGNED     NULL,
    performed_at  DATETIME         NOT NULL,
    remarks       VARCHAR(255)     NULL,
    CONSTRAINT pk_audit          PRIMARY KEY (audit_id),
    CONSTRAINT fk_audit_failure  FOREIGN KEY (failure_id)
        REFERENCES Failure_Reports (failure_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_audit_user     FOREIGN KEY (performed_by)
        REFERENCES Users (user_id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Indexes on common search / filter columns (SRS 4.1)
-- (FK columns are indexed automatically by InnoDB.)
-- ---------------------------------------------------------------------
CREATE INDEX ix_users_role            ON Users (role);
CREATE INDEX ix_equipment_category    ON Equipment (category);
CREATE INDEX ix_equipment_model       ON Equipment (manufacturer, model_number);
CREATE INDEX ix_equipment_status      ON Equipment (equipment_status);
CREATE INDEX ix_equipment_warranty    ON Equipment (warranty_expiry);
CREATE INDEX ix_failures_date         ON Failure_Reports (reported_date);
CREATE INDEX ix_failures_type         ON Failure_Reports (failure_type);
CREATE INDEX ix_failures_status       ON Failure_Reports (report_status);
CREATE INDEX ix_failures_eq_date      ON Failure_Reports (equipment_id, reported_date);
CREATE INDEX ix_repairs_dates         ON Repairs (start_date, completion_date);
CREATE INDEX ix_repairs_outcome       ON Repairs (repair_outcome);
CREATE INDEX ix_audit_time            ON Failure_Audit (performed_at);
CREATE FULLTEXT INDEX ft_failures_desc ON Failure_Reports (description);
