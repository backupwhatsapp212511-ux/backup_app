 -- ============================================================
-- Smart Computer Hardware Inventory & Maintenance System
-- MySQL Schema
-- ============================================================

CREATE DATABASE IF NOT EXISTS hw_inventory
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE hw_inventory;

-- ------------------------------------------------------------
-- assets: the core hardware inventory table
-- ------------------------------------------------------------
CREATE TABLE assets (
    asset_id        INT AUTO_INCREMENT PRIMARY KEY,
    asset_tag       VARCHAR(30)  NOT NULL UNIQUE,
    category        ENUM('Desktop','Laptop','Server','Monitor','Printer',
                          'Networking','Peripheral','Storage','Other') NOT NULL,
    name            VARCHAR(120) NOT NULL,
    manufacturer    VARCHAR(80),
    model           VARCHAR(120),
    serial_number   VARCHAR(120) UNIQUE,
    purchase_date   DATE,
    purchase_cost   DECIMAL(10,2),
    vendor          VARCHAR(120),
    location         VARCHAR(120),
    assigned_to     VARCHAR(120),
    department      VARCHAR(120),
    status          ENUM('Active','In Repair','In Storage','Retired','Disposed')
                        NOT NULL DEFAULT 'Active',
    notes           TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_assets_status (status),
    INDEX idx_assets_category (category)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- warranties: warranty coverage tied to an asset
-- ------------------------------------------------------------
CREATE TABLE warranties (
    warranty_id     INT AUTO_INCREMENT PRIMARY KEY,
    asset_id        INT NOT NULL,
    provider        VARCHAR(120) NOT NULL,
    warranty_type   ENUM('Manufacturer','Extended','Third-Party','Service Contract')
                        NOT NULL DEFAULT 'Manufacturer',
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    coverage_details TEXT,
    cost            DECIMAL(10,2),
    contact_info    VARCHAR(200),
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE,
    INDEX idx_warranty_end (end_date)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- maintenance_schedules: recurring/planned maintenance cadence
-- ------------------------------------------------------------
CREATE TABLE maintenance_schedules (
    schedule_id       INT AUTO_INCREMENT PRIMARY KEY,
    asset_id          INT NOT NULL,
    maintenance_type  VARCHAR(120) NOT NULL,
    frequency_days    INT NOT NULL,          -- e.g. 90 = quarterly
    last_performed    DATE,
    next_due_date     DATE NOT NULL,
    assigned_technician VARCHAR(120),
    active            TINYINT(1) NOT NULL DEFAULT 1,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE,
    INDEX idx_sched_due (next_due_date)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- maintenance_records: completed / logged maintenance history
-- ------------------------------------------------------------
CREATE TABLE maintenance_records (
    record_id        INT AUTO_INCREMENT PRIMARY KEY,
    asset_id         INT NOT NULL,
    schedule_id      INT NULL,
    maintenance_type VARCHAR(120) NOT NULL,
    status           ENUM('Scheduled','In Progress','Completed','Overdue','Cancelled')
                         NOT NULL DEFAULT 'Scheduled',
    scheduled_date   DATE,
    completed_date   DATE,
    technician       VARCHAR(120),
    cost             DECIMAL(10,2),
    description      TEXT,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE,
    FOREIGN KEY (schedule_id) REFERENCES maintenance_schedules(schedule_id) ON DELETE SET NULL,
    INDEX idx_maint_status (status)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- configurations: hardware specs / components per asset
-- ------------------------------------------------------------
CREATE TABLE configurations (
    config_id       INT AUTO_INCREMENT PRIMARY KEY,
    asset_id        INT NOT NULL,
    component_type  VARCHAR(60) NOT NULL,     -- CPU, RAM, Storage, GPU, OS, etc.
    component_name  VARCHAR(150) NOT NULL,
    specification   VARCHAR(200),
    quantity        INT NOT NULL DEFAULT 1,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- users: simple system users (for future auth / assignment)
-- ------------------------------------------------------------
CREATE TABLE users (
    user_id         INT AUTO_INCREMENT PRIMARY KEY,
    full_name       VARCHAR(120) NOT NULL,
    email           VARCHAR(150) UNIQUE,
    department      VARCHAR(120),
    role            VARCHAR(60) DEFAULT 'Staff',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- Useful views
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_warranty_status AS
SELECT
    w.warranty_id, a.asset_id, a.asset_tag, a.name, w.provider, w.end_date,
    DATEDIFF(w.end_date, CURDATE()) AS days_remaining,
    CASE
        WHEN w.end_date < CURDATE() THEN 'Expired'
        WHEN DATEDIFF(w.end_date, CURDATE()) <= 30 THEN 'Expiring Soon'
        ELSE 'Active'
    END AS warranty_status
FROM warranties w
JOIN assets a ON a.asset_id = w.asset_id;

CREATE OR REPLACE VIEW v_maintenance_due AS
SELECT
    s.schedule_id, a.asset_id, a.asset_tag, a.name, s.maintenance_type,
    s.next_due_date, DATEDIFF(s.next_due_date, CURDATE()) AS days_until_due,
    CASE
        WHEN s.next_due_date < CURDATE() THEN 'Overdue'
        WHEN DATEDIFF(s.next_due_date, CURDATE()) <= 14 THEN 'Due Soon'
        ELSE 'Scheduled'
    END AS due_status
FROM maintenance_schedules s
JOIN assets a ON a.asset_id = s.asset_id
WHERE s.active = 1;
