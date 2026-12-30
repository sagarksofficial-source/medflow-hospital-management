"""MedFlow hospital management demo. Run with python app.py."""
import json
import csv
import io
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import ai_assistant
import extended
import exports
import auth

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('MEDFLOW_DATABASE_PATH', ROOT / 'medflow.sqlite3'))
STATIC = ROOT / 'static'
SCHEMAS = {
    'patients': ('name', 'age', 'gender', 'phone', 'blood_group'),
    'doctors': ('name', 'specialty', 'phone', 'availability', 'department_id'),
    'appointments': ('patient_id', 'doctor_id', 'date', 'time', 'status', 'reason'),
    'bills': ('patient_id', 'description', 'amount', 'status'),
    'rooms': ('number', 'floor', 'room_type', 'status'),
    'inventory': ('name', 'category', 'quantity', 'reorder_level', 'unit'),
}
SCHEMAS.update(extended.SCHEMAS)


@contextmanager
def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS patients (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, age INTEGER NOT NULL, gender TEXT NOT NULL, phone TEXT NOT NULL, blood_group TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS doctors (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, specialty TEXT NOT NULL, phone TEXT NOT NULL, availability TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS appointments (id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL REFERENCES patients(id), doctor_id INTEGER NOT NULL REFERENCES doctors(id), date TEXT NOT NULL, time TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS bills (id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL REFERENCES patients(id), description TEXT NOT NULL, amount REAL NOT NULL, status TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS rooms (id INTEGER PRIMARY KEY AUTOINCREMENT, number TEXT NOT NULL UNIQUE, floor INTEGER NOT NULL, room_type TEXT NOT NULL, status TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL, quantity INTEGER NOT NULL, reorder_level INTEGER NOT NULL, unit TEXT NOT NULL);
        ''')
        db.executescript((ROOT / 'db' / 'examples_schema.sql').read_text(encoding='utf-8'))
        extended.initialize(db)
        auth.initialize(db)
        if not db.execute("SELECT 1 FROM settings WHERE key='operations_seeded'").fetchone():
            db.executemany('INSERT OR IGNORE INTO rooms (number,floor,room_type,status) VALUES (?,?,?,?)', [
                ('101', 1, 'General', 'Available'), ('102', 1, 'General', 'Occupied'),
                ('201', 2, 'Private', 'Available'), ('202', 2, 'Private', 'Maintenance')])
            db.executemany('INSERT INTO inventory (name,category,quantity,reorder_level,unit) VALUES (?,?,?,?,?)', [
                ('Bed linens', 'Linen', 40, 10, 'sets'), ('Disposable cups', 'General', 80, 20, 'pieces'),
                ('Hand soap', 'Housekeeping', 4, 8, 'bottles'), ('Cleaning cloths', 'Housekeeping', 25, 5, 'pieces')])
            db.execute("INSERT INTO settings VALUES ('operations_seeded','1')")
        if db.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone():
            extended.seed(db)
            return
        db.executemany('INSERT INTO patients (name,age,gender,phone,blood_group) VALUES (?,?,?,?,?)', [
            ('Olivia Bennett', 32, 'Female', '555-0101', 'O+'), ('James Carter', 45, 'Male', '555-0102', 'A+'),
            ('Amelia Hayes', 28, 'Female', '555-0103', 'B+'), ('Noah Wilson', 56, 'Male', '555-0104', 'AB+'),
            ('Sophia Mitchell', 39, 'Female', '555-0105', 'O-'), ('Liam Parker', 24, 'Male', '555-0106', 'A-'),
            ('Mia Thompson', 61, 'Female', '555-0107', 'O+'), ('Ethan Brooks', 36, 'Male', '555-0108', 'B-')])
        db.executemany('INSERT INTO doctors (name,specialty,phone,availability) VALUES (?,?,?,?)', [
            ('Dr. Sarah Chen', 'Cardiology', '555-0201', 'On duty'), ('Dr. Marcus Reed', 'Neurology', '555-0202', 'On duty'),
            ('Dr. Priya Shah', 'Pediatrics', '555-0203', 'On duty'), ('Dr. Elena Torres', 'Orthopedics', '555-0204', 'Off duty')])
        today = date.today()
        rows = [(1, 1, today, '09:00', 'Completed', 'Cardiology checkup'), (2, 2, today, '10:30', 'Confirmed', 'Neurology consultation'),
                (3, 3, today, '11:15', 'Confirmed', 'Pediatric consultation'), (4, 1, today, '14:00', 'Pending', 'Follow-up visit'),
                (5, 3, today, '15:30', 'Confirmed', 'General consultation'), (6, 4, today + timedelta(days=1), '09:30', 'Confirmed', 'Orthopedic consultation'),
                (7, 1, today + timedelta(days=1), '11:00', 'Pending', 'Follow-up visit')]
        db.executemany('INSERT INTO appointments (patient_id,doctor_id,date,time,status,reason) VALUES (?,?,?,?,?,?)',
                       [(p, d, day.isoformat(), t, s, r) for p, d, day, t, s, r in rows])
        db.executemany('INSERT INTO bills (patient_id,description,amount,status) VALUES (?,?,?,?)', [
            (1, 'Cardiology checkup', 180, 'Paid'), (2, 'Neurology consultation', 220, 'Unpaid'),
            (3, 'Pediatric consultation', 150, 'Paid'), (4, 'Follow-up visit', 95, 'Unpaid')])
        db.execute("INSERT INTO settings VALUES ('seeded','1')")
        extended.seed(db)


def validate(resource, data):
    if resource in extended.SCHEMAS:
        return extended.validate(resource, data)
    values = {}
    for field in SCHEMAS[resource]:
        value = data.get(field)
        if field == 'department_id':
            if value in (None, ''):
                values[field] = None
            else:
                try:
                    values[field] = int(value)
                except (TypeError, ValueError):
                    raise ValueError('Select a department.') from None
            continue
        if value is None or str(value).strip() == '':
            raise ValueError(f'{field.replace("_", " ").title()} is required.')
        if field in ('age', 'patient_id', 'doctor_id', 'floor', 'quantity', 'reorder_level'):
            try:
                value = int(value)
            except (TypeError, ValueError):
                raise ValueError(f'{field} must be a whole number.') from None
            minimum = 1 if field in ('patient_id', 'doctor_id') else 0
            maximum = 130 if field == 'age' else 100 if field == 'floor' else 100000000
            if not minimum <= value <= maximum:
                raise ValueError(f'Invalid {field}.')
        elif field == 'amount':
            try:
                value = float(value)
            except (TypeError, ValueError):
                raise ValueError('Amount must be a number.') from None
            if not 0 <= value <= 100000000:
                raise ValueError('Amount must be between 0 and 100000000.')
        else:
            value = str(value).strip()
        values[field] = value
    choices = {'gender': ('Female', 'Male', 'Other', 'Prefer not to say'), 'blood_group': ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'Unknown'),
               'availability': ('On duty', 'Off duty')}
    if resource == 'appointments':
        choices['status'] = ('Confirmed', 'Pending', 'Completed', 'Cancelled')
        try:
            date.fromisoformat(values['date'])
            datetime.strptime(values['time'], '%H:%M')
        except ValueError:
            raise ValueError('Enter a valid date and time.') from None
    if resource == 'bills':
        choices['status'] = ('Paid', 'Unpaid')
    if resource == 'rooms':
        choices['status'] = ('Available', 'Occupied', 'Maintenance')
        choices['room_type'] = ('General', 'Private', 'Shared', 'Other')
    for field, allowed in choices.items():
        if field in values and values[field] not in allowed:
            raise ValueError(f'Invalid {field}.')
    return values


def report_summary():
    with connect() as db:
        return {
            'appointments': [dict(r) for r in db.execute(
                'SELECT status, COUNT(*) AS count FROM appointments GROUP BY status ORDER BY status')],
            'billing': [dict(r) for r in db.execute(
                'SELECT status, SUM(amount) AS amount FROM bills GROUP BY status ORDER BY status')],
            'rooms': [dict(r) for r in db.execute(
                'SELECT status, COUNT(*) AS count FROM rooms GROUP BY status ORDER BY status')],
            'low_stock': [dict(r) for r in db.execute(
                'SELECT name, quantity, reorder_level, unit FROM inventory WHERE quantity <= reorder_level ORDER BY name')],
        }


def record_activity(db, actor, action, entity, entity_id=None):
    """Record a staff action without copying patient or billing details."""
    db.execute('''INSERT INTO activity_log
                  (actor_user_id,actor_name,actor_role,action,entity,entity_id)
                  VALUES (?,?,?,?,?,?)''',
               (actor.get('id'), actor.get('full_name') or actor.get('username') or 'Unknown staff',
                actor.get('role', 'unknown'), action, entity, entity_id))


class Handler(SimpleHTTPRequestHandler):
    login_attempts = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def token(self):
        from http.cookies import SimpleCookie
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie', ''))
            return cookie['medflow_session'].value if 'medflow_session' in cookie else None
        except Exception:
            return None

    def actor(self):
        with connect() as db:
            return auth.find_session(db, self.token())

    def set_session_cookie(self, token, max_age):
        secure = '; Secure' if os.environ.get('MEDFLOW_COOKIE_SECURE', '').lower() in ('1','true','yes') else ''
        self.send_header('Set-Cookie', f'medflow_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}{secure}')

    def auth_required(self):
        actor = self.actor()
        if not actor:
            self.send_json(401, {'error':'Sign in to continue.'})
            return None
        return actor

    def has_access(self, actor, resource, method=None):
        role = actor['role']
        if resource == 'medications':
            allowed = role == 'admin' or (method == 'GET' and role in ('clinician','inventory')) or (method in ('POST','PUT','DELETE') and role == 'inventory')
        elif resource == 'prescriptions':
            allowed = role == 'admin' or (method in ('GET','POST','PUT') and role == 'clinician') or (method == 'GET' and role == 'inventory')
        else:
            allowed = auth.can_access(role, resource)
        if allowed:
            return True
        self.send_json(403, {'error':'Your staff role does not have access to this section.'})
        return False

    def read_json(self, maximum=8192):
        length = int(self.headers.get('Content-Length', 0))
        if not 0 < length <= maximum:
            raise ValueError('Invalid request size.')
        value = json.loads(self.rfile.read(length))
        if not isinstance(value, dict):
            raise ValueError('Invalid request.')
        return value

    def auth_status(self):
        with connect() as db:
            return self.send_json(200, {'configured': bool(db.execute('SELECT 1 FROM users WHERE role=\'admin\' AND active=1').fetchone())})

    def login(self):
        try:
            data = self.read_json()
            username = data.get('username','')
            password = data.get('password','')
            if not isinstance(username,str) or not isinstance(password,str) or len(username)>80 or len(password)>256:
                raise ValueError('Enter a valid username and password.')
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self.send_json(400, {'error':str(exc)})
        now = datetime.now().timestamp()
        ip = self.client_address[0]
        attempts = [stamp for stamp in self.login_attempts.get(ip,[]) if now-stamp < 60]
        if len(attempts) >= 8:
            self.login_attempts[ip] = attempts
            return self.send_json(429, {'error':'Too many sign-in attempts. Wait one minute and try again.'})
        with connect() as db:
            user = db.execute('SELECT * FROM users WHERE username=? AND active=1',(username,)).fetchone()
            valid = auth.verify_password(password,user['password_hash']) if user else False
            if not valid:
                attempts.append(now)
                self.login_attempts[ip] = attempts
                return self.send_json(401, {'error':'Username or password is incorrect.'})
            self.login_attempts.pop(ip,None)
            record_activity(db, dict(user), 'signed in', 'session')
            token, expires = auth.issue_session(db,user['id'])
            safe = {k:user[k] for k in ('id','username','full_name','role')}
        body = json.dumps({'user':safe}).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.set_session_cookie(token, expires-int(datetime.now().timestamp()))
        self.end_headers()
        self.wfile.write(body)

    def logout(self):
        actor = self.actor()
        with connect() as db:
            if actor:
                record_activity(db, actor, 'signed out', 'session')
            auth.revoke_session(db,self.token())
        self.send_response(200)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Set-Cookie','medflow_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0')
        self.send_header('Content-Length','11')
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def change_password(self, actor):
        try:
            data = self.read_json()
            current = data.get('current_password', '')
            new = data.get('new_password', '')
            if not isinstance(current,str) or not isinstance(new,str):
                raise ValueError('Enter both passwords as text.')
            if len(current) > 256:
                raise ValueError('Current password is incorrect.')
            if not 12 <= len(new) <= 256:
                raise ValueError('New password must be between 12 and 256 characters.')
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self.send_json(400, {'error':str(exc)})
        with connect() as db:
            user = db.execute('SELECT password_hash FROM users WHERE id=? AND active=1',(actor['id'],)).fetchone()
            if not user or not auth.verify_password(current,user['password_hash']):
                return self.send_json(400, {'error':'Current password is incorrect.'})
            if current == new:
                return self.send_json(400, {'error':'Choose a new password different from your current password.'})
            auth.update_password(db, actor['id'], self.token(), new)
            record_activity(db, actor, 'changed own password', 'staff account', actor['id'])
        return self.send_json(200, {'ok':True})

    def users_endpoint(self, ident=None, editing=False):
        actor = self.auth_required()
        if not actor:
            return
        if actor['role'] != 'admin':
            return self.send_json(403, {'error':'Only an administrator can manage staff accounts.'})
        if self.command == 'GET':
            with connect() as db:
                rows = db.execute('SELECT id,username,full_name,role,active,created_at FROM users ORDER BY username').fetchall()
            return self.send_json(200,[dict(row) for row in rows])
        try:
            data = self.read_json()
            with connect() as db:
                user = db.execute('SELECT * FROM users WHERE id=?',(ident,)).fetchone() if ident else None
                if editing and not user:
                    return self.send_json(404, {'error':'Staff account not found.'})
                if editing:
                    role = data.get('role',user['role'])
                    full_name = data.get('full_name',user['full_name'])
                    if not isinstance(role,str):
                        raise ValueError('Choose a valid role.')
                    if not isinstance(full_name,str) or not 2 <= len(full_name.strip()) <= 100:
                        raise ValueError('Enter a name between 2 and 100 characters.')
                    active = int(data.get('active',user['active']))
                    if role not in auth.ROLES or active not in (0,1):
                        raise ValueError('Choose a valid role and active status.')
                    if ident == actor['id'] and not active:
                        raise ValueError('You cannot deactivate your own account.')
                    if user['role']=='admin' and (role!='admin' or not active):
                        count = db.execute('SELECT COUNT(*) FROM users WHERE role=\'admin\' AND active=1').fetchone()[0]
                        if count <= 1:
                            raise ValueError('Keep at least one active administrator.')
                    password = data.get('password','')
                    if not isinstance(password,str):
                        raise ValueError('Password must be text.')
                    if password:
                        if ident == actor['id']:
                            raise ValueError('Sign out and ask another administrator to reset your password.')
                        if len(password) < 12 or len(password) > 256:
                            raise ValueError('Password must be between 12 and 256 characters.')
                        db.execute('UPDATE users SET full_name=?,role=?,active=?,password_hash=? WHERE id=?',
                                   (full_name.strip(),role,active,auth.hash_password(password),ident))
                        db.execute('DELETE FROM auth_sessions WHERE user_id=?',(ident,))
                    else:
                        db.execute('UPDATE users SET full_name=?,role=?,active=? WHERE id=?',
                                   (full_name.strip(),role,active,ident))
                    result = {'id':ident,'username':user['username'],'full_name':full_name.strip(),'role':role,'active':active}
                    if password:
                        action = 'reset password for staff account'
                    elif not active:
                        action = 'deactivated staff account'
                    elif not user['active']:
                        action = 'activated staff account'
                    else:
                        action = 'updated staff account'
                    record_activity(db, actor, action, 'staff account', ident)
                else:
                    auth.create_user(db,data.get('username',''),data.get('full_name',''),
                                     data.get('password',''),data.get('role',''))
                    result = {'id':db.execute('SELECT id FROM users WHERE username=?',(data['username'].strip(),)).fetchone()[0]}
                    record_activity(db, actor, 'created staff account', 'staff account', result['id'])
            return self.send_json(200 if editing else 201,result)
        except sqlite3.IntegrityError:
            return self.send_json(409, {'error':'That username is already in use.'})
        except (ValueError,TypeError,KeyError) as exc:
            return self.send_json(400, {'error':str(exc)})

    def route(self):
        parts = urlparse(self.path).path.strip('/').split('/')
        if len(parts) not in (2, 3) or parts[0] != 'api' or parts[1] not in SCHEMAS:
            return None, None
        if len(parts) == 3 and not parts[2].isdigit():
            return None, None
        return parts[1], int(parts[2]) if len(parts) == 3 else None

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/api/auth/status':
            return self.auth_status()
        if path == '/api/auth/me':
            actor = self.auth_required()
            return self.send_json(200, {'user':{k:actor[k] for k in ('id','username','full_name','role')}}) if actor else None
        if path == '/api/users':
            return self.users_endpoint()
        if not path.startswith('/api/'):
            return super().do_GET()
        actor = self.auth_required()
        if not actor:
            return
        if path == '/api/audit':
            if actor['role'] != 'admin':
                return self.send_json(403, {'error':'Only an administrator can view the activity log.'})
            with connect() as db:
                rows = db.execute('''SELECT id,actor_name,actor_role,action,entity,entity_id,occurred_at
                                     FROM activity_log ORDER BY id DESC LIMIT 500''').fetchall()
            return self.send_json(200, [dict(row) for row in rows])
        if path == '/api/assistant/status':
            if not self.has_access(actor,'assistant'):
                return
            return self.send_json(200, {'configured':ai_assistant.configured()})
        if path == '/api/assistant' and not self.has_access(actor,'assistant'):
            return
        if path.startswith('/api/reports') or path == '/api/analytics' or path == '/api/exports/workbook.xlsx':
            if not auth.can_open(actor['role'],'reports'):
                return self.send_json(403, {'error':'Your staff role cannot view reports.'})
        if path in ('/api/insights','/api/notifications'):
            page = 'forecasts' if path.endswith('/insights') else 'notifications'
            if not auth.can_open(actor['role'],page):
                return self.send_json(403, {'error':'Your staff role cannot view this section.'})
        if path == '/api/scheduling/slots' and not auth.can_open(actor['role'],'scheduling'):
            return self.send_json(403, {'error':'Your staff role cannot view schedules.'})
        if path == '/api/assistant/slots' and not auth.can_open(actor['role'],'scheduling'):
            return self.send_json(403, {'error':'Your staff role cannot request schedule suggestions.'})
        if path.startswith('/api/bills/') and path.endswith('/invoice.pdf') and not auth.can_access(actor['role'],'bills'):
            return self.send_json(403, {'error':'Your staff role cannot view invoices.'})
        if path == '/api/analytics':
            with connect() as db:
                return self.send_json(200, extended.analytics(db))
        if path == '/api/insights':
            with connect() as db:
                return self.send_json(200, extended.insights(db))
        if path == '/api/notifications':
            with connect() as db:
                result = extended.notifications(db)
                if actor['role'] not in ('admin','inventory'):
                    result.pop('medication_low_stock',None)
                return self.send_json(200, result)
        if path == '/api/scheduling/slots':
            from urllib.parse import parse_qs
            query = parse_qs(urlparse(self.path).query)
            try:
                doctor = int(query.get('doctor_id', [''])[0])
                with connect() as db:
                    result = extended.slots(db, doctor, query.get('date', [''])[0])
                return self.send_json(200, {'slots': result})
            except ValueError as exc:
                return self.send_json(400, {'error': str(exc)})
        if path == '/api/exports/workbook.xlsx':
            with connect() as db:
                body = exports.workbook(extended.analytics(db), extended.insights(db))
            return self.send_file_bytes(body, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'medflow-report.xlsx')
        parts = path.strip('/').split('/')
        if len(parts) == 4 and parts[:2] == ['api','bills'] and parts[2].isdigit() and parts[3] == 'invoice.pdf':
            with connect() as db:
                bill = db.execute('SELECT b.*,p.name AS patient_name FROM bills b JOIN patients p ON p.id=b.patient_id WHERE b.id=?',(int(parts[2]),)).fetchone()
                if not bill:
                    return self.send_json(404, {'error':'Bill not found.'})
                body = exports.invoice(dict(bill), extended.paid_total(db, int(parts[2])))
            return self.send_file_bytes(body, 'application/pdf', 'invoice-' + parts[2] + '.pdf')
        if path == '/api/reports/summary':
            return self.send_json(200, report_summary())
        if path == '/api/reports/export.csv':
            summary = report_summary()
            output = io.StringIO(newline='')
            writer = csv.writer(output)
            writer.writerow(['section', 'category', 'value', 'unit'])
            for section in ('appointments', 'rooms'):
                for row in summary[section]:
                    writer.writerow([section, row['status'], row['count'], 'count'])
            for row in summary['billing']:
                writer.writerow(['billing', row['status'], row['amount'], 'USD'])
            for row in summary['low_stock']:
                writer.writerow(['low_stock', row['name'], row['quantity'], row['unit']])
            body = output.getvalue().encode('utf-8-sig')
            self.send_response(200)
            self.send_header('Content-Type', 'text/csv; charset=utf-8')
            self.send_header('Content-Disposition', 'attachment; filename="medflow-report.csv"')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        resource, ident = self.route()
        if not resource:
            return self.send_json(404, {'error': 'Record not found.'})
        if not self.has_access(actor,resource,'GET'):
            return
        with connect() as db:
            if resource == 'prescriptions':
                query = '''SELECT p.*,pt.name AS patient_name,d.name AS doctor_name,
                                  m.name AS medication_name,m.strength AS medication_strength
                           FROM prescriptions p JOIN patients pt ON pt.id=p.patient_id
                           JOIN doctors d ON d.id=p.doctor_id
                           JOIN medications m ON m.id=p.medication_id'''
                if ident is None:
                    rows = db.execute(query + ' ORDER BY p.id DESC').fetchall()
                    return self.send_json(200, [dict(row) for row in rows])
                row = db.execute(query + ' WHERE p.id=?',(ident,)).fetchone()
                return self.send_json(200, dict(row)) if row else self.send_json(404, {'error':'Record not found.'})
            if ident is None:
                rows = db.execute(f'SELECT * FROM {resource} ORDER BY id DESC').fetchall()
                return self.send_json(200, [dict(row) for row in rows])
            row = db.execute(f'SELECT * FROM {resource} WHERE id=?', (ident,)).fetchone()
            return self.send_json(200, dict(row)) if row else self.send_json(404, {'error': 'Record not found.'})

    def save(self, editing, actor):
        resource, ident = self.route()
        if not resource or (editing and ident is None) or (not editing and ident is not None):
            return self.send_json(404, {'error': 'Record not found.'})
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 65536:
                raise ValueError('Invalid request size.')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError('Invalid record.')
            values = validate(resource, data)
            weeks = 1
            if not editing and resource in ('shifts','doctor_schedules'):
                weeks = int(data.get('repeat_weeks', 1))
                if not 1 <= weeks <= 12:
                    raise ValueError('Choose 1 to 12 weeks.')
            with connect() as db:
                if editing and not db.execute(f'SELECT 1 FROM {resource} WHERE id=?',(ident,)).fetchone():
                    return self.send_json(404, {'error': 'Record not found.'})
                old = extended.before_save(db, resource, values, ident)
                if editing:
                    assignments = ','.join(f'{key}=?' for key in values)
                    cursor = db.execute(f'UPDATE {resource} SET {assignments} WHERE id=?', (*values.values(), ident))
                    if not cursor.rowcount:
                        return self.send_json(404, {'error': 'Record not found.'})
                else:
                    fields = ','.join(values)
                    marks = ','.join('?' for _ in values)
                    ident = db.execute(f'INSERT INTO {resource} ({fields}) VALUES ({marks})', tuple(values.values())).lastrowid
                extended.after_save(db, resource, ident, values, old)
                record_activity(db, actor, 'updated record' if editing else 'created record', resource, ident)
                first_id = ident
                for week in range(1, weeks):
                    repeated = {**values, 'date': (date.fromisoformat(values['date']) + timedelta(weeks=week)).isoformat()}
                    extended.before_save(db, resource, repeated, None)
                    fields = ','.join(repeated)
                    marks = ','.join('?' for _ in repeated)
                    repeated_id = db.execute(f'INSERT INTO {resource} ({fields}) VALUES ({marks})', tuple(repeated.values())).lastrowid
                    record_activity(db, actor, 'created repeated record', resource, repeated_id)
            return self.send_json(200 if editing else 201, {'id': first_id, 'count':weeks})
        except (ValueError, TypeError, OverflowError, json.JSONDecodeError) as exc:
            return self.send_json(400, {'error': str(exc)})
        except sqlite3.IntegrityError:
            message = 'Room number already exists.' if resource == 'rooms' else 'A duplicate or referenced record prevents this change.'
            return self.send_json(400, {'error': message})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == '/api/auth/login':
            return self.login()
        if path == '/api/auth/logout':
            if not self.auth_required():
                return
            return self.logout()
        if path == '/api/auth/password':
            actor = self.auth_required()
            return self.change_password(actor) if actor else None
        if path == '/api/users':
            return self.users_endpoint()
        actor = self.auth_required()
        if not actor:
            return
        parts = path.strip('/').split('/')
        if len(parts) == 4 and parts[:2] == ['api','prescriptions'] and parts[3] == 'dispense':
            if not parts[2].isdigit():
                return self.send_json(404, {'error':'Prescription not found.'})
            if actor['role'] not in ('admin','inventory'):
                return self.send_json(403, {'error':'Only pharmacy staff can dispense prescriptions.'})
            try:
                with connect() as db:
                    result = extended.dispense_prescription(db, int(parts[2]))
                    record_activity(db, actor, 'dispensed prescription', 'prescription', result['id'])
                    record_activity(db, actor, 'created medication bill', 'bill', result['bill_id'])
                return self.send_json(200, result)
            except LookupError as exc:
                return self.send_json(404, {'error':str(exc)})
            except ValueError as exc:
                return self.send_json(400, {'error':str(exc)})
        if path == '/api/assistant/slots' and not auth.can_open(actor['role'],'scheduling'):
            return self.send_json(403, {'error':'Your staff role cannot request schedule suggestions.'})
        if path == '/api/assistant' and not self.has_access(actor,'assistant'):
            return
        if urlparse(self.path).path == '/api/assistant/slots':
            return self.suggest_slot()
        if urlparse(self.path).path == '/api/assistant':
            return self.ask_assistant()
        resource, _ = self.route()
        if not resource:
            return self.send_json(404, {'error':'Record not found.'})
        if not self.has_access(actor,resource,'POST'):
            return
        self.save(False, actor)

    def ask_assistant(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 8192:
                raise ValueError('Invalid request size.')
            data = json.loads(self.rfile.read(length))
            question = data.get('question', '') if isinstance(data, dict) else ''
            language = data.get('language', 'English') if isinstance(data, dict) else 'English'
            if language not in ('English','Hindi','Kannada'):
                raise ValueError('Choose English, Hindi, or Kannada.')
            if not isinstance(question, str) or not 1 <= len(question.strip()) <= 1000:
                raise ValueError('Enter a question of up to 1,000 characters.')
        except (ValueError, TypeError) as exc:
            return self.send_json(400, {'error': str(exc)})
        if not ai_assistant.configured():
            return self.send_json(503, {'error': 'Set OPENAI_API_KEY and restart the app to enable the assistant.'})
        with connect() as db:
            snapshot = {
                'date': date.today().isoformat(),
                'patient_count': db.execute('SELECT COUNT(*) FROM patients').fetchone()[0],
                'doctors_on_duty': db.execute("SELECT COUNT(*) FROM doctors WHERE availability='On duty'").fetchone()[0],
                'appointments_today_by_status': {
                    row['status']: row['count'] for row in db.execute(
                        'SELECT status, COUNT(*) AS count FROM appointments WHERE date=? GROUP BY status',
                        (date.today().isoformat(),))
                },
                'unpaid_total_usd': db.execute(
                    "SELECT COALESCE(SUM(amount), 0) FROM bills WHERE status='Unpaid'").fetchone()[0],
                'available_rooms': db.execute("SELECT COUNT(*) FROM rooms WHERE status='Available'").fetchone()[0],
                'low_stock_items': db.execute('SELECT COUNT(*) FROM inventory WHERE quantity <= reorder_level').fetchone()[0],
                'departments': [dict(r) for r in db.execute('SELECT name,location FROM departments ORDER BY name')],
                'forecast': extended.insights(db),
                'monthly_revenue': extended.analytics(db)['revenue'],
            }
        try:
            answer = ai_assistant.generate_answer('Respond in ' + language + '. ' + question.strip(), snapshot)
            return self.send_json(200, {'answer': answer})
        except ai_assistant.AssistantError as exc:
            return self.send_json(502, {'error': str(exc)})

    def suggest_slot(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 8192:
                raise ValueError('Invalid request size.')
            data = json.loads(self.rfile.read(length))
            doctor = int(data.get('doctor_id', 0))
            day = data.get('date', '')
            with connect() as db:
                available = extended.slots(db, doctor, day)
        except (ValueError, TypeError, AttributeError) as exc:
            return self.send_json(400, {'error': str(exc)})
        if not ai_assistant.configured():
            return self.send_json(503, {'error':'Set OPENAI_API_KEY and restart the app to enable AI suggestions.'})
        try:
            answer = ai_assistant.generate_answer(
                'Suggest one of the supplied available times. If none are available, say so.',
                {'date':day,'available_times':available})
            return self.send_json(200, {'answer':answer})
        except ai_assistant.AssistantError as exc:
            return self.send_json(502, {'error':str(exc)})

    def do_PUT(self):
        if urlparse(self.path).path.startswith('/api/users/'):
            parts = urlparse(self.path).path.strip('/').split('/')
            if len(parts)!=3 or not parts[2].isdigit():
                return self.send_json(404, {'error':'Staff account not found.'})
            return self.users_endpoint(int(parts[2]),True)
        actor = self.auth_required()
        if not actor:
            return
        resource,_ = self.route()
        if not resource:
            return self.send_json(404, {'error':'Record not found.'})
        if not self.has_access(actor,resource,'PUT'):
            return
        self.save(True, actor)

    def do_DELETE(self):
        actor = self.auth_required()
        if not actor:
            return
        resource, ident = self.route()
        if not resource or ident is None:
            return self.send_json(404, {'error': 'Record not found.'})
        if not self.has_access(actor,resource,'DELETE'):
            return
        try:
            with connect() as db:
                old = db.execute(f'SELECT * FROM {resource} WHERE id=?',(ident,)).fetchone()
                cursor = db.execute(f'DELETE FROM {resource} WHERE id=?', (ident,))
                if not cursor.rowcount:
                    return self.send_json(404, {'error': 'Record not found.'})
                extended.after_delete(db, resource, old)
                record_activity(db, actor, 'deleted record', resource, ident)
            return self.send_json(200, {'ok': True})
        except sqlite3.IntegrityError:
            return self.send_json(409, {'error': 'This record is referenced by another record and cannot be deleted.'})

    def send_file_bytes(self, body, content_type, filename):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Disposition', 'attachment; filename="' + filename + '"')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Run the local MedFlow demo.')
    parser.add_argument('--built', action='store_true', help='Serve the built frontend from dist/')
    args = parser.parse_args()
    if args.built:
        STATIC = ROOT / 'dist'
        if not (STATIC / 'index.html').is_file():
            parser.error('Run python build_frontend.py first.')
    initialize()
    print('MedFlow is running at http://127.0.0.1:8000', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8000), Handler).serve_forever()
