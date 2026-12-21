-- JOIN: appointments with patient and doctor names
SELECT a.date, a.time, p.name AS patient, d.name AS doctor
FROM appointments AS a
JOIN patients AS p ON p.id = a.patient_id
JOIN doctors AS d ON d.id = a.doctor_id
ORDER BY a.date, a.time;

-- GROUP BY: number of visits per doctor, including doctors with no visits
SELECT d.name, COUNT(a.id) AS visit_count
FROM doctors AS d
LEFT JOIN appointments AS a ON a.doctor_id = d.id
GROUP BY d.id, d.name
ORDER BY visit_count DESC, d.name;

-- Subquery: bills above the average bill amount
SELECT id, description, amount
FROM bills
WHERE amount > (SELECT AVG(amount) FROM bills)
ORDER BY amount DESC;

-- View: read the appointment_details view
SELECT * FROM appointment_details ORDER BY date, time;

-- Aggregate: unpaid balance by patient
SELECT p.name, SUM(b.amount) AS unpaid_balance
FROM patients AS p
JOIN bills AS b ON b.patient_id = p.id
WHERE b.status = 'Unpaid'
GROUP BY p.id, p.name
ORDER BY unpaid_balance DESC;
