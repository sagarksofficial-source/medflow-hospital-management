"""Administrative modules for the MedFlow student demo."""
from datetime import date, datetime, timedelta
from collections import defaultdict
import sqlite3

SCHEMAS = {
    'departments': ('name', 'location'),
    'staff': ('name', 'department_id', 'job_title'),
    'shifts': ('staff_id', 'date', 'start_time', 'end_time'),
    'attendance': ('staff_id', 'date', 'check_in', 'check_out'),
    'doctor_schedules': ('doctor_id', 'date', 'start_time', 'end_time', 'slot_minutes'),
    'beds': ('room_id', 'label', 'condition'),
    'stays': ('bed_id', 'patient_id', 'admitted_on', 'discharged_on'),
    'queue': ('appointment_id', 'status'),
    'transport': ('patient_id', 'pickup', 'destination', 'date', 'time', 'vehicle', 'status'),
    'payments': ('bill_id', 'amount', 'paid_on'),
    'claims': ('bill_id', 'provider', 'reference', 'status'),
    'expenses': ('description', 'category', 'amount', 'date'),
    'stock_usage': ('item_id', 'quantity', 'used_on'),
}
REFERENCES = {
    'department_id': 'departments', 'staff_id': 'staff', 'doctor_id': 'doctors',
    'room_id': 'rooms', 'bed_id': 'beds', 'patient_id': 'patients',
    'appointment_id': 'appointments', 'bill_id': 'bills', 'item_id': 'inventory',
}
OPTIONAL = {'discharged_on', 'check_out', 'vehicle'}
DATES = {'date', 'admitted_on', 'discharged_on', 'paid_on', 'used_on'}
TIMES = {'start_time', 'end_time', 'check_in', 'check_out', 'time'}
CHOICES = {
    'beds': ('condition', ('Ready', 'Maintenance')),
    'queue': ('status', ('Waiting', 'Called', 'Served', 'Cancelled')),
    'transport': ('status', ('Requested', 'Booked', 'Completed', 'Cancelled')),
    'claims': ('status', ('Draft', 'Submitted', 'Approved', 'Rejected')),
}


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS departments (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, location TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS staff (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, department_id INTEGER NOT NULL REFERENCES departments(id), job_title TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS shifts (id INTEGER PRIMARY KEY AUTOINCREMENT, staff_id INTEGER NOT NULL REFERENCES staff(id), date TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS attendance (id INTEGER PRIMARY KEY AUTOINCREMENT, staff_id INTEGER NOT NULL REFERENCES staff(id), date TEXT NOT NULL, check_in TEXT NOT NULL, check_out TEXT, UNIQUE(staff_id,date));
    CREATE TABLE IF NOT EXISTS doctor_schedules (id INTEGER PRIMARY KEY AUTOINCREMENT, doctor_id INTEGER NOT NULL REFERENCES doctors(id), date TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL, slot_minutes INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS beds (id INTEGER PRIMARY KEY AUTOINCREMENT, room_id INTEGER NOT NULL REFERENCES rooms(id), label TEXT NOT NULL UNIQUE, condition TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS stays (id INTEGER PRIMARY KEY AUTOINCREMENT, bed_id INTEGER NOT NULL REFERENCES beds(id), patient_id INTEGER NOT NULL REFERENCES patients(id), admitted_on TEXT NOT NULL, discharged_on TEXT);
    CREATE TABLE IF NOT EXISTS queue (id INTEGER PRIMARY KEY AUTOINCREMENT, appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(id), status TEXT NOT NULL, ticket_date TEXT NOT NULL, ticket_number INTEGER NOT NULL, UNIQUE(ticket_date,ticket_number));
    CREATE TABLE IF NOT EXISTS transport (id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL REFERENCES patients(id), pickup TEXT NOT NULL, destination TEXT NOT NULL, date TEXT NOT NULL, time TEXT NOT NULL, vehicle TEXT, status TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS payments (id INTEGER PRIMARY KEY AUTOINCREMENT, bill_id INTEGER NOT NULL REFERENCES bills(id), amount REAL NOT NULL, paid_on TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS claims (id INTEGER PRIMARY KEY AUTOINCREMENT, bill_id INTEGER NOT NULL REFERENCES bills(id), provider TEXT NOT NULL, reference TEXT NOT NULL, status TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, description TEXT NOT NULL, category TEXT NOT NULL, amount REAL NOT NULL, date TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS stock_usage (id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL REFERENCES inventory(id), quantity INTEGER NOT NULL, used_on TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS idx_schedule_day ON doctor_schedules(doctor_id,date);
    CREATE INDEX IF NOT EXISTS idx_stays_bed ON stays(bed_id,discharged_on);
    CREATE INDEX IF NOT EXISTS idx_payment_bill ON payments(bill_id);
    """)
    if 'department_id' not in {row['name'] for row in db.execute('PRAGMA table_info(doctors)')}:
        db.execute('ALTER TABLE doctors ADD COLUMN department_id INTEGER REFERENCES departments(id)')
    if 'vehicle' not in {row['name'] for row in db.execute('PRAGMA table_info(transport)')}:
        db.execute('ALTER TABLE transport ADD COLUMN vehicle TEXT')


def seed(db):
    if db.execute("SELECT 1 FROM settings WHERE key='extended_seeded'").fetchone():
        return
    today = date.today().isoformat()
    db.executemany('INSERT OR IGNORE INTO departments (name,location) VALUES (?,?)',
                   [('Cardiology','Floor 1'),('Neurology','Floor 2'),('Pediatrics','Floor 1'),('Orthopedics','Floor 2')])
    dept = db.execute("SELECT id FROM departments WHERE name='Cardiology'").fetchone()[0]
    db.execute('UPDATE doctors SET department_id=(SELECT id FROM departments WHERE lower(name)=lower(doctors.specialty)) WHERE department_id IS NULL')
    staff = db.execute('INSERT INTO staff (name,department_id,job_title) VALUES (?,?,?)',
                       ('Alex Morgan',dept,'Coordinator')).lastrowid
    db.execute('INSERT INTO shifts (staff_id,date,start_time,end_time) VALUES (?,?,?,?)', (staff,today,'09:00','17:00'))
    db.execute('INSERT INTO attendance (staff_id,date,check_in) VALUES (?,?,?)', (staff,today,'09:00'))
    for row in db.execute('SELECT id FROM doctors').fetchall():
        for offset in range(7):
            day = (date.today() + timedelta(days=offset)).isoformat()
            db.execute('INSERT INTO doctor_schedules (doctor_id,date,start_time,end_time,slot_minutes) VALUES (?,?,?,?,?)',
                       (row['id'],day,'09:00','17:00',30))
    room = db.execute('SELECT id FROM rooms ORDER BY id LIMIT 1').fetchone()
    patient = db.execute('SELECT id FROM patients ORDER BY id LIMIT 1').fetchone()
    if room:
        bed = db.execute('INSERT INTO beds (room_id,label,condition) VALUES (?,?,?)', (room[0],'Bed A','Ready')).lastrowid
        if patient:
            db.execute('INSERT INTO stays (bed_id,patient_id,admitted_on) VALUES (?,?,?)', (bed,patient[0],today))
    appointment = db.execute('SELECT id FROM appointments WHERE date=? ORDER BY time LIMIT 1',(today,)).fetchone()
    if appointment:
        db.execute('INSERT INTO queue (appointment_id,status,ticket_date,ticket_number) VALUES (?,?,?,?)',
                   (appointment[0],'Waiting',today,1))
    for bill in db.execute("SELECT id,amount FROM bills WHERE status='Paid'").fetchall():
        db.execute('INSERT INTO payments (bill_id,amount,paid_on) VALUES (?,?,?)', (bill['id'],bill['amount'],today))
    # Fictional history makes the lab charts and estimates useful on first run.
    doctor = db.execute('SELECT id FROM doctors ORDER BY id LIMIT 1').fetchone()
    if patient and doctor:
        for offset in range(1,29):
            day = date.today() - timedelta(days=offset)
            for n in range(1 + (day.weekday() % 3)):
                db.execute('INSERT INTO appointments (patient_id,doctor_id,date,time,status,reason) VALUES (?,?,?,?,?,?)',
                           (patient[0],doctor[0],day.isoformat(),f'{9+n:02d}:00','Completed','Demo historical visit'))
        for months in (1,2,3):
            day = (date.today().replace(day=1) - timedelta(days=1))
            for _ in range(months-1):
                day = day.replace(day=1) - timedelta(days=1)
            bill = db.execute('INSERT INTO bills (patient_id,description,amount,status) VALUES (?,?,?,?)',
                              (patient[0],'Demo historical visit',100 + months*25,'Paid')).lastrowid
            db.execute('INSERT INTO payments (bill_id,amount,paid_on) VALUES (?,?,?)',(bill,100+months*25,day.isoformat()))
    for item in db.execute('SELECT id FROM inventory ORDER BY id').fetchall():
        for offset in (3,7,12):
            db.execute('INSERT INTO stock_usage (item_id,quantity,used_on) VALUES (?,?,?)',
                       (item[0],1,(date.today()-timedelta(days=offset)).isoformat()))
    db.execute("INSERT INTO settings VALUES ('extended_seeded','1')")


def validate(resource, data):
    values = {}
    for field in SCHEMAS[resource]:
        value = data.get(field)
        if value is None or str(value).strip() == '':
            if field in OPTIONAL:
                values[field] = None
                continue
            raise ValueError(field.replace('_',' ').title() + ' is required.')
        if field in REFERENCES or field in ('quantity','slot_minutes'):
            try:
                value = int(str(value))
            except (ValueError, TypeError):
                raise ValueError(field + ' must be a whole number.') from None
            if not 1 <= value <= 100000000:
                raise ValueError(field + ' must be positive.')
        elif field == 'amount':
            try:
                value = round(float(value), 2)
            except (ValueError, TypeError, OverflowError):
                raise ValueError('Enter a valid amount.') from None
            if not 0 < value <= 100000000:
                raise ValueError('Amount must be positive.')
        else:
            value = str(value).strip()
        if field in DATES:
            try:
                value = date.fromisoformat(value).isoformat()
            except ValueError:
                raise ValueError('Enter a valid date.') from None
        if field in TIMES:
            try:
                value = datetime.strptime(value, '%H:%M').strftime('%H:%M')
            except ValueError:
                raise ValueError('Enter a valid time.') from None
        values[field] = value
    if resource in CHOICES:
        field, options = CHOICES[resource]
        if values[field] not in options:
            raise ValueError('Invalid ' + field + '.')
    if 'start_time' in values and values['end_time'] <= values['start_time']:
        raise ValueError('End time must be after start time on the same day.')
    if resource == 'doctor_schedules' and values['slot_minutes'] not in (15, 30, 45, 60):
        raise ValueError('Choose a slot length of 15, 30, 45, or 60 minutes.')
    if resource == 'attendance' and values['check_out'] and values['check_out'] < values['check_in']:
        raise ValueError('Check-out must be after check-in on the same day.')
    if resource == 'stays' and values['discharged_on'] and values['discharged_on'] < values['admitted_on']:
        raise ValueError('Discharge cannot be before admission.')
    if resource == 'transport' and values['status'] == 'Booked' and not values['vehicle']:
        raise ValueError('Enter an ambulance identifier for a booked trip.')
    return values


def paid_total(db, bill_id, exclude=None):
    return round(db.execute('SELECT COALESCE(SUM(amount),0) FROM payments WHERE bill_id=? AND (? IS NULL OR id<>?)',
                            (bill_id,exclude,exclude)).fetchone()[0], 2)


def sync_bill(db, bill_id):
    bill = db.execute('SELECT amount FROM bills WHERE id=?',(bill_id,)).fetchone()
    if bill:
        status = 'Paid' if paid_total(db,bill_id) >= bill['amount'] else 'Unpaid'
        db.execute('UPDATE bills SET status=? WHERE id=?',(status,bill_id))


def before_save(db, resource, values, ident):
    old = db.execute('SELECT * FROM ' + resource + ' WHERE id=?',(ident,)).fetchone() if ident else None
    for field, table in REFERENCES.items():
        if field in values and values[field] is not None:
            if not db.execute('SELECT 1 FROM ' + table + ' WHERE id=?',(values[field],)).fetchone():
                raise ValueError('Select an existing ' + table.replace('_',' ') + ' record.')
    if resource == 'appointments':
        if values['status'] != 'Cancelled' and db.execute(
            "SELECT 1 FROM appointments WHERE doctor_id=? AND date=? AND time=? AND status<>'Cancelled' AND (? IS NULL OR id<>?)",
            (values['doctor_id'],values['date'],values['time'],ident,ident)).fetchone():
            raise ValueError('This doctor already has an appointment at that time.')
        if old and old['date'] != values['date'] and db.execute(
            'SELECT 1 FROM queue WHERE appointment_id=?',(ident,)).fetchone():
            raise ValueError('Remove the queue ticket before changing the appointment date.')
    if resource == 'doctor_schedules':
        overlap = db.execute('SELECT 1 FROM doctor_schedules WHERE doctor_id=? AND date=? AND start_time<? AND end_time>? AND (? IS NULL OR id<>?)',
            (values['doctor_id'],values['date'],values['end_time'],values['start_time'],ident,ident)).fetchone()
        if overlap:
            raise ValueError('This doctor already has an overlapping schedule.')
    if resource == 'shifts' and db.execute(
        'SELECT 1 FROM shifts WHERE staff_id=? AND date=? AND start_time<? AND end_time>? AND (? IS NULL OR id<>?)',
        (values['staff_id'],values['date'],values['end_time'],values['start_time'],ident,ident)).fetchone():
        raise ValueError('This staff member already has an overlapping shift.')
    if resource == 'transport' and values['status'] == 'Booked' and db.execute(
        "SELECT 1 FROM transport WHERE vehicle=? AND date=? AND time=? AND status='Booked' AND (? IS NULL OR id<>?)",
        (values['vehicle'],values['date'],values['time'],ident,ident)).fetchone():
        raise ValueError('This ambulance already has a booking at that time.')
    if resource == 'stays':
        bed = db.execute('SELECT condition FROM beds WHERE id=?',(values['bed_id'],)).fetchone()
        if bed['condition'] != 'Ready':
            raise ValueError('This bed is in maintenance.')
        end = values['discharged_on'] or '9999-12-31'
        overlap = db.execute('SELECT 1 FROM stays WHERE (bed_id=? OR patient_id=?) AND admitted_on<=? AND COALESCE(discharged_on,\'9999-12-31\')>=? AND (? IS NULL OR id<>?)',
            (values['bed_id'],values['patient_id'],end,values['admitted_on'],ident,ident)).fetchone()
        if overlap:
            raise ValueError('The bed or patient already has an overlapping stay.')
    if resource == 'beds' and old and values['condition'] == 'Maintenance' and db.execute(
        'SELECT 1 FROM stays WHERE bed_id=? AND discharged_on IS NULL',(ident,)).fetchone():
        raise ValueError('Discharge the current stay before marking this bed for maintenance.')
    if resource == 'queue':
        appt = db.execute('SELECT date,status FROM appointments WHERE id=?',(values['appointment_id'],)).fetchone()
        if appt['status'] == 'Cancelled':
            raise ValueError('A cancelled appointment cannot enter the queue.')
        if not old or old['appointment_id'] != values['appointment_id']:
            values['ticket_date'] = appt['date']
            values['ticket_number'] = db.execute('SELECT COALESCE(MAX(ticket_number),0)+1 FROM queue WHERE ticket_date=?',
                                                (appt['date'],)).fetchone()[0]
    if resource == 'payments':
        bill = db.execute('SELECT amount FROM bills WHERE id=?',(values['bill_id'],)).fetchone()
        if round(paid_total(db,values['bill_id'],ident) + values['amount'],2) > bill['amount']:
            raise ValueError('Payment exceeds the outstanding balance.')
    if resource == 'bills' and old and values['amount'] < paid_total(db,ident):
        raise ValueError('Bill amount cannot be below payments already recorded.')
    if resource == 'stock_usage':
        stock = db.execute('SELECT quantity FROM inventory WHERE id=?',(values['item_id'],)).fetchone()[0]
        if old and old['item_id'] == values['item_id']:
            stock += old['quantity']
        if values['quantity'] > stock:
            raise ValueError('Usage exceeds available stock.')
        if old:
            db.execute('UPDATE inventory SET quantity=quantity+? WHERE id=?',(old['quantity'],old['item_id']))
        db.execute('UPDATE inventory SET quantity=quantity-? WHERE id=?',(values['quantity'],values['item_id']))
    return dict(old) if old else None


def after_save(db, resource, ident, values, old):
    if resource == 'appointments' and values['status'] == 'Cancelled':
        db.execute("UPDATE queue SET status='Cancelled' WHERE appointment_id=?",(ident,))
    if resource == 'payments':
        if old:
            sync_bill(db,old['bill_id'])
        sync_bill(db,values['bill_id'])
    if resource == 'bills':
        total = paid_total(db,ident)
        if values['status'] == 'Paid' and total < values['amount']:
            db.execute('INSERT INTO payments (bill_id,amount,paid_on) VALUES (?,?,?)',
                       (ident,round(values['amount']-total,2),date.today().isoformat()))
        sync_bill(db,ident)


def after_delete(db, resource, old):
    if not old:
        return
    if resource == 'payments':
        sync_bill(db,old['bill_id'])
    if resource == 'stock_usage':
        db.execute('UPDATE inventory SET quantity=quantity+? WHERE id=?',(old['quantity'],old['item_id']))


def slots(db, doctor_id, day):
    try:
        day = date.fromisoformat(day).isoformat()
    except (TypeError, ValueError):
        raise ValueError('Enter a valid date.') from None
    if not db.execute('SELECT 1 FROM doctors WHERE id=?',(doctor_id,)).fetchone():
        raise ValueError('Select an existing doctor.')
    booked = [datetime.fromisoformat(day + 'T' + r['time']) for r in db.execute(
        "SELECT time FROM appointments WHERE doctor_id=? AND date=? AND status<>'Cancelled'",(doctor_id,day))]
    result = []
    for row in db.execute('SELECT * FROM doctor_schedules WHERE doctor_id=? AND date=? ORDER BY start_time',(doctor_id,day)):
        current = datetime.fromisoformat(day + 'T' + row['start_time'])
        end = datetime.fromisoformat(day + 'T' + row['end_time'])
        step = timedelta(minutes=row['slot_minutes'])
        while current + step <= end:
            label = current.strftime('%H:%M')
            if not any(current < start + step and current + step > start for start in booked) and (
                day != date.today().isoformat() or current > datetime.now()):
                result.append(label)
            current += step
    return result if day >= date.today().isoformat() else []


def insights(db):
    today = date.today()
    start = (today - timedelta(days=30)).isoformat()
    daily = db.execute('SELECT date,COUNT(*) AS count FROM appointments WHERE date>=? AND date<? AND status<>? GROUP BY date',
                       (start,today.isoformat(),'Cancelled')).fetchall()
    weekdays = defaultdict(list)
    counts = {row['date']:row['count'] for row in daily}
    if len(daily) >= 2:
        first = date.fromisoformat(min(counts))
        day = first
        while day < today:
            weekdays[day.weekday()].append(counts.get(day.isoformat(),0))
            day += timedelta(days=1)
    demand = []
    for offset in range(1,8):
        day = today + timedelta(days=offset)
        history = weekdays[day.weekday()]
        demand.append({'date':day.isoformat(),'estimate':round(sum(history)/len(history),1) if len(history)>=2 else None})
    usage = []
    for item in db.execute('SELECT id,name,quantity,reorder_level,unit FROM inventory ORDER BY name'):
        row = db.execute('SELECT SUM(quantity) AS total,COUNT(DISTINCT used_on) AS days FROM stock_usage WHERE item_id=? AND used_on>=? AND used_on<?',
                         (item['id'],start,today.isoformat())).fetchone()
        rate = row['total']/30 if row['days'] >= 2 else None
        usage.append({'name':item['name'],'quantity':item['quantity'],'unit':item['unit'],
                      'days_left':round(item['quantity']/rate,1) if rate else None,
                      'days_to_reorder':round(max(0,item['quantity']-item['reorder_level'])/rate,1) if rate else None})
    return {'demand':demand,'inventory':usage}


def analytics(db):
    revenue = [dict(r) for r in db.execute("SELECT substr(paid_on,1,7) AS month,SUM(amount) AS amount FROM payments GROUP BY month ORDER BY month")]
    departments = [dict(r) for r in db.execute('SELECT dep.name,COUNT(a.id) AS count FROM departments dep LEFT JOIN doctors d ON d.department_id=dep.id LEFT JOIN appointments a ON a.doctor_id=d.id GROUP BY dep.id,dep.name ORDER BY dep.name')]
    balances = [dict(r) for r in db.execute('SELECT b.id,b.description,b.amount,COALESCE(SUM(p.amount),0) AS paid FROM bills b LEFT JOIN payments p ON p.bill_id=b.id GROUP BY b.id ORDER BY b.id')]
    return {'revenue':revenue,'departments':departments,'balances':balances}


def notifications(db):
    now = datetime.now()
    end = now + timedelta(hours=24)
    upcoming = []
    for row in db.execute("SELECT id,date,time FROM appointments WHERE date>=? AND date<=? AND status IN ('Pending','Confirmed') ORDER BY date,time",
                          (now.date().isoformat(),end.date().isoformat())):
        when = datetime.fromisoformat(row['date'] + 'T' + row['time'])
        if now <= when <= end:
            upcoming.append(dict(row))
    low = [dict(r) for r in db.execute('SELECT name,quantity,reorder_level,unit FROM inventory WHERE quantity<=reorder_level ORDER BY name')]
    return {'upcoming':upcoming,'low_stock':low}
