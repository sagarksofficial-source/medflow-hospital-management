import json
import io
import os
import sqlite3
import tempfile
import threading
import unittest
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, HTTPCookieProcessor, build_opener

import app
import ai_assistant


class MedFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.original_db = app.DB
        app.DB = Path(cls.temp.name) / 'test.sqlite3'
        cls.env_patch = patch.dict(os.environ, {
            'MEDFLOW_ADMIN_USERNAME': 'testadmin',
            'MEDFLOW_ADMIN_PASSWORD': 'test-password-123',
        })
        cls.env_patch.start()
        app.initialize()
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'
        cls.opener = build_opener(HTTPCookieProcessor())
        login = Request(cls.base + '/api/auth/login', data=json.dumps({
            'username': 'testadmin', 'password': 'test-password-123'
        }).encode(), headers={'Content-Type': 'application/json'})
        cls.opener.open(login).close()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        app.DB = cls.original_db
        cls.env_patch.stop()
        cls.temp.cleanup()

    def request(self, path, method='GET', data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = Request(self.base + '/api/' + path, data=body, method=method,
                      headers={'Content-Type': 'application/json'})
        try:
            with self.opener.open(req) as response:
                return response.status, json.load(response)
        except HTTPError as exc:
            return exc.code, json.load(exc)

    def test_staff_login_roles_and_account_management(self):
        anonymous = build_opener(HTTPCookieProcessor())
        with anonymous.open(self.base + '/api/auth/status') as response:
            self.assertTrue(json.load(response)['configured'])
        with self.assertRaises(HTTPError) as unauthenticated:
            anonymous.open(self.base + '/api/patients')
        self.assertEqual(unauthenticated.exception.code, 401)

        status, created = self.request('users', 'POST', {
            'username': 'reception1', 'full_name': 'Reception Staff',
            'password': 'reception-password-1', 'role': 'receptionist',
        })
        self.assertEqual(status, 201)
        staff_id = created['id']
        audit_status, initial_log = self.request('audit')
        self.assertEqual(audit_status, 200)
        self.assertTrue(any(row['action'] == 'created staff account' and row['entity_id'] == staff_id for row in initial_log))
        staff = build_opener(HTTPCookieProcessor())

        def staff_request(path, method='GET', data=None):
            body = json.dumps(data).encode() if data is not None else None
            req = Request(self.base + '/api/' + path, data=body, method=method,
                          headers={'Content-Type': 'application/json'})
            try:
                with staff.open(req) as response:
                    return response.status, json.load(response)
            except HTTPError as exc:
                return exc.code, json.load(exc)

        self.assertEqual(staff_request('auth/login', 'POST', {
            'username': 'reception1', 'password': 'reception-password-1',
        })[0], 200)
        self.assertEqual(staff_request('patients')[0], 200)
        self.assertEqual(staff_request('bills')[0], 403)

        status, edited = self.request(f'users/{staff_id}', 'PUT', {
            'full_name': 'Billing Staff', 'role': 'billing',
            'password': 'billing-password-123',
        })
        self.assertEqual(status, 200)
        self.assertEqual(edited['role'], 'billing')
        self.assertEqual(staff_request('patients')[0], 401)
        self.assertEqual(staff_request('auth/login', 'POST', {
            'username': 'reception1', 'password': 'reception-password-1',
        })[0], 401)
        self.assertEqual(staff_request('auth/login', 'POST', {
            'username': 'reception1', 'password': 'billing-password-123',
        })[0], 200)
        self.assertEqual(staff_request('bills')[0], 200)
        self.assertEqual(staff_request('rooms')[0], 403)
        self.assertEqual(staff_request('audit')[0], 403)

        self.assertEqual(self.request('users/1', 'PUT', {'active': 0})[0], 400)
        self.assertEqual(self.request(f'users/{staff_id}', 'PUT', {'active': 0})[0], 200)
        actions = [row['action'] for row in self.request('audit')[1] if row['entity_id'] == staff_id]
        self.assertIn('reset password for staff account', actions)
        self.assertIn('deactivated staff account', actions)
        self.assertEqual(staff_request('bills')[0], 401)
        self.assertEqual(staff_request('auth/login', 'POST', {
            'username': 'reception1', 'password': 'billing-password-123',
        })[0], 401)

        self.assertEqual(self.request('users', 'POST', {
            'username': 'admin2', 'full_name': 'Second Administrator',
            'password': 'admin2-password-1', 'role': 'admin',
        })[0], 201)
        account = build_opener(HTTPCookieProcessor())
        other_session = build_opener(HTTPCookieProcessor())

        def account_request(opener, path, method='GET', data=None):
            body = json.dumps(data).encode() if data is not None else None
            req = Request(self.base + '/api/' + path, data=body, method=method,
                          headers={'Content-Type': 'application/json'})
            try:
                with opener.open(req) as response:
                    return response.status, json.load(response)
            except HTTPError as exc:
                return exc.code, json.load(exc)

        credentials = {'username': 'admin2', 'password': 'admin2-password-1'}
        self.assertEqual(account_request(account, 'auth/login', 'POST', credentials)[0], 200)
        self.assertEqual(account_request(other_session, 'auth/login', 'POST', credentials)[0], 200)
        self.assertEqual(account_request(account, 'auth/password', 'POST', {
            'current_password': 'wrong-password-123', 'new_password': 'admin2-password-2',
        })[0], 400)
        self.assertEqual(account_request(account, 'auth/password', 'POST', {
            'current_password': 'admin2-password-1', 'new_password': 'short',
        })[0], 400)
        self.assertEqual(account_request(account, 'auth/password', 'POST', {
            'current_password': 'admin2-password-1', 'new_password': 'admin2-password-2',
        })[0], 200)
        self.assertEqual(account_request(account, 'audit')[0], 200)
        self.assertEqual(account_request(other_session, 'audit')[0], 401)
        self.assertEqual(account_request(build_opener(HTTPCookieProcessor()), 'auth/login', 'POST', credentials)[0], 401)
        self.assertEqual(account_request(build_opener(HTTPCookieProcessor()), 'auth/login', 'POST', {
            'username': 'admin2', 'password': 'admin2-password-2',
        })[0], 200)

    def test_seed_is_idempotent(self):
        app.initialize()
        status, patients = self.request('patients')
        self.assertEqual(status, 200)
        self.assertEqual(len(patients), 8)

    def test_patient_lifecycle(self):
        patient = dict(name='Test Patient', age=30, gender='Other', phone='555-0199', blood_group='Unknown')
        status, result = self.request('patients', 'POST', patient)
        self.assertEqual(status, 201)
        path = 'patients/' + str(result['id'])
        patient['age'] = 31
        self.assertEqual(self.request(path, 'PUT', patient)[0], 200)
        self.assertEqual(self.request(path)[1]['age'], 31)
        self.assertEqual(self.request(path, 'DELETE')[0], 200)
        self.assertEqual(self.request(path)[0], 404)

    def test_invalid_and_referenced_records(self):
        self.assertEqual(self.request('patients', 'POST', {'name': 'Incomplete'})[0], 400)
        self.assertEqual(self.request('patients/1', 'DELETE')[0], 409)
        bill = dict(patient_id=99999, description='Visit', amount=20, status='Unpaid')
        self.assertEqual(self.request('bills', 'POST', bill)[0], 400)

    def test_static_page(self):
        with self.opener.open(self.base + '/') as response:
            self.assertIn(b'MedFlow', response.read())

    def test_all_resource_operations(self):
        patient = dict(name='Example Patient', age=22, gender='Other', phone='555-0198', blood_group='Unknown')
        doctor = dict(name='Dr. Example', specialty='General practice', phone='555-0298', availability='On duty')
        created = []
        try:
            for resource, data in [('patients', patient), ('doctors', doctor)]:
                status, result = self.request(resource, 'POST', data)
                self.assertEqual(status, 201)
                created.append((resource, result['id']))
            appointment = dict(patient_id=created[0][1], doctor_id=created[1][1], date='2026-12-20',
                               time='10:00', status='Pending', reason='Example visit')
            bill = dict(patient_id=created[0][1], description='Example visit', amount=42.5, status='Unpaid')
            for resource, data in [('appointments', appointment), ('bills', bill)]:
                status, result = self.request(resource, 'POST', data)
                self.assertEqual(status, 201)
                created.append((resource, result['id']))
            for (resource, ident), data in zip(created, [patient, doctor, appointment, bill]):
                path = f'{resource}/{ident}'
                self.assertEqual(self.request(resource)[0], 200)
                self.assertEqual(self.request(path)[0], 200)
                self.assertEqual(self.request(path, 'PUT', data)[0], 200)
                self.assertEqual(self.request(path, 'PUT', {})[0], 400)
                self.assertEqual(self.request(f'{resource}/999999')[0], 404)
                self.assertEqual(self.request(f'{resource}/999999', 'PUT', data)[0], 404)
                self.assertEqual(self.request(f'{resource}/999999', 'DELETE')[0], 404)
                self.assertEqual(self.request(resource, 'POST', {})[0], 400)
            self.assertEqual(self.request('appointments', 'POST', {**appointment, 'date': 'invalid'})[0], 400)
            self.assertEqual(self.request('bills', 'POST', {**bill, 'amount': -1})[0], 400)
        finally:
            for resource, ident in reversed(created):
                self.assertEqual(self.request(f'{resource}/{ident}', 'DELETE')[0], 200)

    def test_lab_view_and_trigger(self):
        with app.connect() as db:
            details = db.execute('SELECT * FROM appointment_details').fetchall()
            self.assertGreater(len(details), 0)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO bills (patient_id, description, amount, status) VALUES (1, 'Example', -1, 'Unpaid')")

    def test_assistant_configuration_and_requests(self):
        with patch.dict(os.environ, {'OPENAI_API_KEY': ''}):
            self.assertEqual(self.request('assistant/status')[1]['configured'], False)
            self.assertEqual(self.request('assistant', 'POST', {'question': ' '})[0], 400)
            self.assertEqual(self.request('assistant', 'POST', {'question': 'How many doctors?'})[0], 503)
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-only'}):
            with patch.object(ai_assistant, 'generate_answer', return_value='Three doctors are on duty.') as generate:
                status, result = self.request('assistant', 'POST', {'question': 'How many doctors are on duty?'})
                self.assertEqual(status, 200)
                self.assertIn('Three', result['answer'])
                snapshot = generate.call_args.args[1]
                self.assertEqual(snapshot['doctors_on_duty'], 3)
                self.assertNotIn('patients', snapshot)

    def test_assistant_response_parsing(self):
        response = {'output': [
            {'type': 'reasoning'},
            {'type': 'message', 'content': [{'type': 'output_text', 'text': 'Example answer'}]},
        ]}
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-only'}):
            with patch.object(ai_assistant, 'urlopen', return_value=io.BytesIO(json.dumps(response).encode())):
                self.assertEqual(ai_assistant.generate_answer('Example question', {}), 'Example answer')

    def test_operations_and_reports(self):
        room = dict(number='999', floor=9, room_type='General', status='Available')
        item = dict(name='Example towels', category='Linen', quantity=3, reorder_level=5, unit='pieces')
        created = []
        try:
            for resource, data in [('rooms', room), ('inventory', item)]:
                status, result = self.request(resource, 'POST', data)
                self.assertEqual(status, 201)
                created.append((resource, result['id']))
                path = f"{resource}/{result['id']}"
                self.assertEqual(self.request(path)[0], 200)
                self.assertEqual(self.request(path, 'PUT', data)[0], 200)
                self.assertEqual(self.request(resource, 'POST', {})[0], 400)
            self.assertEqual(self.request('rooms', 'POST', room)[0], 400)
            self.assertEqual(self.request('inventory', 'POST', {**item, 'quantity': -1})[0], 400)
            status, summary = self.request('reports/summary')
            self.assertEqual(status, 200)
            self.assertTrue(any(r['name'] == 'Example towels' for r in summary['low_stock']))
            with self.opener.open(self.base + '/api/reports/export.csv') as response:
                self.assertIn(b'Example towels', response.read())
        finally:
            for resource, ident in reversed(created):
                self.assertEqual(self.request(f'{resource}/{ident}', 'DELETE')[0], 200)

    def test_extended_records_and_balances(self):
        created = []
        def create(resource, data):
            status, result = self.request(resource, 'POST', data)
            self.assertEqual(status, 201, (resource, result))
            created.append((resource, result['id']))
            self.assertEqual(self.request(f"{resource}/{result['id']}")[0], 200)
            self.assertEqual(self.request(resource, 'POST', {})[0], 400)
            return result['id']
        try:
            dept = create('departments', dict(name='Example department', location='Floor 3'))
            staff = create('staff', dict(name='Example staff', department_id=dept, job_title='Coordinator'))
            create('shifts', dict(staff_id=staff, date='2035-06-01', start_time='09:00', end_time='17:00'))
            create('attendance', dict(staff_id=staff, date='2035-06-01', check_in='09:00', check_out=''))
            schedule = dict(doctor_id=1, date='2035-06-01', start_time='09:00', end_time='10:00', slot_minutes=30)
            create('doctor_schedules', schedule)
            self.assertEqual(self.request('doctor_schedules', 'POST', schedule)[0], 400)
            bed = create('beds', dict(room_id=1, label='Example bed', condition='Ready'))
            create('stays', dict(bed_id=bed, patient_id=2, admitted_on='2035-06-01', discharged_on='2035-06-03'))
            self.assertEqual(self.request('stays', 'POST', dict(bed_id=bed, patient_id=2, admitted_on='2035-06-02'))[0], 400)
            appt = create('appointments', dict(patient_id=2, doctor_id=1, date='2035-06-01', time='09:00', status='Confirmed', reason='Example'))
            queue = create('queue', dict(appointment_id=appt, status='Waiting'))
            self.assertGreater(self.request(f'queue/{queue}')[1]['ticket_number'], 0)
            create('transport', dict(patient_id=2, pickup='Reception', destination='Example clinic', date='2035-06-01', time='10:00', vehicle='AMB-1', status='Booked'))
            bill = create('bills', dict(patient_id=2, description='Example bill', amount=100, status='Unpaid'))
            payment = create('payments', dict(bill_id=bill, amount=40, paid_on='2035-06-01'))
            self.assertEqual(self.request(f'bills/{bill}')[1]['status'], 'Unpaid')
            self.assertEqual(self.request('payments', 'POST', dict(bill_id=bill, amount=61, paid_on='2035-06-01'))[0], 400)
            self.assertEqual(self.request(f'payments/{payment}', 'PUT', dict(bill_id=bill, amount=100, paid_on='2035-06-01'))[0], 200)
            self.assertEqual(self.request(f'bills/{bill}')[1]['status'], 'Paid')
            create('claims', dict(bill_id=bill, provider='Example insurer', reference='EX-1', status='Submitted'))
            create('expenses', dict(description='Example expense', category='Utilities', amount=15, date='2035-06-01'))
            stock = self.request('inventory/1')[1]['quantity']
            create('stock_usage', dict(item_id=1, quantity=1, used_on='2035-06-01'))
            self.assertEqual(self.request('inventory/1')[1]['quantity'], stock-1)
        finally:
            for resource, ident in reversed(created):
                self.assertEqual(self.request(f'{resource}/{ident}', 'DELETE')[0], 200, resource)

    def test_medication_prescription_and_dispensing(self):
        medication = {
            'name':'Test pharmacy item','strength':'10 mg','form':'Tablet','unit_price':1.25,
            'stock_quantity':2,'reorder_level':1,'status':'Active',
        }
        status, created = self.request('medications','POST',medication)
        self.assertEqual(status,201)
        medication_id = created['id']
        self.assertEqual(self.request('medications','POST',{**medication,'stock_quantity':-1})[0],400)
        self.assertEqual(self.request('medications','POST',{**medication,'form':'Invalid'})[0],400)

        prescription = {
            'patient_id':2,'doctor_id':1,'medication_id':medication_id,'dose':'1 tablet',
            'frequency':'As directed','duration_days':5,'quantity':3,
            'prescribed_on':date.today().isoformat(),'status':'Active','instructions':'Demo test only',
        }
        status, result = self.request('prescriptions','POST',prescription)
        self.assertEqual(status,201)
        prescription_id = result['id']
        self.assertEqual(self.request(f'prescriptions/{prescription_id}','PUT',
                                      {**prescription,'status':'Dispensed'})[0],400)

        self.assertEqual(self.request('users','POST',{
            'username':'pharmacy1','full_name':'Pharmacy Staff','password':'pharmacy-password-1','role':'inventory',
        })[0],201)
        pharmacy = build_opener(HTTPCookieProcessor())
        login = Request(self.base + '/api/auth/login',data=json.dumps({
            'username':'pharmacy1','password':'pharmacy-password-1',
        }).encode(),headers={'Content-Type':'application/json'})
        pharmacy.open(login).close()

        def pharmacy_request(path, method='GET', data=None):
            body = json.dumps(data).encode() if data is not None else None
            req = Request(self.base + '/api/' + path,data=body,method=method,
                          headers={'Content-Type':'application/json'})
            try:
                with pharmacy.open(req) as response:
                    return response.status,json.load(response)
            except HTTPError as exc:
                return exc.code,json.load(exc)

        self.assertEqual(pharmacy_request('medications')[0],200)
        self.assertEqual(pharmacy_request('prescriptions')[0],200)
        self.assertEqual(pharmacy_request(f'prescriptions/{prescription_id}','PUT',prescription)[0],403)
        self.assertEqual(pharmacy_request(f'prescriptions/{prescription_id}/dispense','POST',{})[0],400)
        self.assertEqual(self.request(f'prescriptions/{prescription_id}')[1]['status'],'Active')

        stocked = {**medication,'stock_quantity':2}
        status, stocked_result = self.request('medications','POST',{**stocked,'name':'Dispense test item'})
        self.assertEqual(status,201)
        status, ready = self.request('prescriptions','POST',{**prescription,'medication_id':stocked_result['id'],'quantity':2})
        self.assertEqual(status,201)
        status, dispensed = pharmacy_request(f"prescriptions/{ready['id']}/dispense",'POST',{})
        self.assertEqual(status,200)
        self.assertEqual(dispensed['status'],'Dispensed')
        self.assertEqual(dispensed['bill_amount'],2.5)
        self.assertEqual(self.request(f"bills/{dispensed['bill_id']}")[1]['status'],'Unpaid')
        self.assertEqual(pharmacy_request(f"prescriptions/{ready['id']}/dispense",'POST',{})[0],400)
        self.assertEqual(self.request(f"medications/{stocked_result['id']}")[1]['stock_quantity'],0)
        self.assertEqual(self.request(f"prescriptions/{ready['id']}")[1]['status'],'Dispensed')

        self.assertEqual(self.request('users','POST',{
            'username':'clinician1','full_name':'Clinician Staff','password':'clinician-password-1','role':'clinician',
        })[0],201)
        clinician = build_opener(HTTPCookieProcessor())
        login = Request(self.base + '/api/auth/login',data=json.dumps({
            'username':'clinician1','password':'clinician-password-1',
        }).encode(),headers={'Content-Type':'application/json'})
        clinician.open(login).close()
        clinician_read = Request(self.base + '/api/medications',headers={'Content-Type':'application/json'})
        self.assertEqual(clinician.open(clinician_read).status,200)
        clinician_write = Request(self.base + '/api/medications',data=json.dumps(medication).encode(),method='POST',
                                  headers={'Content-Type':'application/json'})
        with self.assertRaises(HTTPError) as denied_catalog_write:
            clinician.open(clinician_write)
        self.assertEqual(denied_catalog_write.exception.code,403)
        prescription_data = {**prescription,'medication_id':medication_id,'quantity':1}
        clinician_prescription = Request(self.base + '/api/prescriptions',data=json.dumps(prescription_data).encode(),
                                         headers={'Content-Type':'application/json'})
        self.assertEqual(clinician.open(clinician_prescription).status,201)
        clinician_dispense = Request(self.base + f'/api/prescriptions/{prescription_id}/dispense',data=b'{}',method='POST',
                                     headers={'Content-Type':'application/json'})
        with self.assertRaises(HTTPError) as denied_dispense:
            clinician.open(clinician_dispense)
        self.assertEqual(denied_dispense.exception.code,403)

    def test_exports_forecasts_and_suggestions(self):
        for path in ('analytics','insights','notifications'):
            self.assertEqual(self.request(path)[0], 200)
        day = (date.today() + timedelta(days=1)).isoformat()
        self.assertEqual(self.request('scheduling/slots?doctor_id=1&date=invalid')[0], 400)
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-only'}):
            with patch.object(ai_assistant, 'generate_answer', return_value='Try 09:00.') as generate:
                self.assertEqual(self.request('assistant/slots', 'POST', dict(doctor_id=1,date=day))[0], 200)
                self.assertIn('available_times', generate.call_args.args[1])
                self.assertEqual(self.request('assistant', 'POST', dict(question='Summarize',language='Kannada'))[0], 200)
                self.assertIn('Kannada', generate.call_args.args[0])
        with self.opener.open(self.base + '/api/bills/1/invoice.pdf') as response:
            self.assertTrue(response.read().startswith(b'%PDF-1.4'))
        with self.opener.open(self.base + '/api/exports/workbook.xlsx') as response:
            with zipfile.ZipFile(io.BytesIO(response.read())) as workbook:
                for name in workbook.namelist():
                    ET.fromstring(workbook.read(name))

    def test_weekly_repeat_is_atomic(self):
        schedule = dict(doctor_id=1, date='2036-01-01', start_time='12:00', end_time='13:00', slot_minutes=30)
        status, result = self.request('doctor_schedules', 'POST', {**schedule,'repeat_weeks':2})
        self.assertEqual(status, 201)
        try:
            self.assertEqual(result['count'], 2)
            rows = self.request('doctor_schedules')[1]
            created = [r for r in rows if r['doctor_id']==1 and r['date'] in ('2036-01-01','2036-01-08')]
            self.assertEqual(len(created), 2)
            self.assertEqual(self.request('doctor_schedules', 'POST', {**schedule,'repeat_weeks':2})[0], 400)
        finally:
            for row in self.request('doctor_schedules')[1]:
                if row['doctor_id']==1 and row['date'] in ('2036-01-01','2036-01-08'):
                    self.request(f"doctor_schedules/{row['id']}", 'DELETE')


if __name__ == '__main__':
    unittest.main()
