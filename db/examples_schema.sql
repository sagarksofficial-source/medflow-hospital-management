-- Re-runnable additions for the DBMS lab.
CREATE VIEW IF NOT EXISTS appointment_details AS
SELECT a.id, a.date, a.time, a.status,
       p.name AS patient_name, d.name AS doctor_name, d.specialty
FROM appointments AS a
JOIN patients AS p ON p.id = a.patient_id
JOIN doctors AS d ON d.id = a.doctor_id;

-- Keep bill amounts nonnegative even when a row is written directly in SQL.
CREATE TRIGGER IF NOT EXISTS bill_amount_insert
BEFORE INSERT ON bills
WHEN NEW.amount < 0
BEGIN
    SELECT RAISE(ABORT, 'Bill amount cannot be negative');
END;

CREATE TRIGGER IF NOT EXISTS bill_amount_update
BEFORE UPDATE OF amount ON bills
WHEN NEW.amount < 0
BEGIN
    SELECT RAISE(ABORT, 'Bill amount cannot be negative');
END;
