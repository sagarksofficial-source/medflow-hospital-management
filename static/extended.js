// Definitions shared by the administrative record screens.
const extraSpecs = {
  departments:[['name','Department name','text'],['location','Location','text']],
  staff:[['name','Staff name','text'],['department_id','Department','departments'],['job_title','Job title','text']],
  shifts:[['staff_id','Staff member','staff'],['date','Date','date'],['start_time','Start time','time'],['end_time','End time','time']],
  attendance:[['staff_id','Staff member','staff'],['date','Date','date'],['check_in','Check-in','time'],['check_out','Check-out','time',true]],
  doctor_schedules:[['doctor_id','Doctor','doctors'],['date','Date','date'],['start_time','Start time','time'],['end_time','End time','time'],['slot_minutes','Slot minutes',['15','30','45','60']]],
  beds:[['room_id','Room','rooms'],['label','Bed label','text'],['condition','Condition',['Ready','Maintenance']]],
  stays:[['bed_id','Bed','beds'],['patient_id','Patient','patients'],['admitted_on','Admission date','date'],['discharged_on','Discharge date','date',true]],
  queue:[['appointment_id','Appointment','appointments'],['status','Status',['Waiting','Called','Served','Cancelled']]],
  transport:[['patient_id','Patient','patients'],['pickup','Pickup location','text'],['destination','Destination','text'],['date','Date','date'],['time','Time','time'],['vehicle','Ambulance identifier','text',true],['status','Status',['Requested','Booked','Completed','Cancelled']]],
  payments:[['bill_id','Bill','bills'],['amount','Amount (USD)','number'],['paid_on','Payment date','date']],
  claims:[['bill_id','Bill','bills'],['provider','Insurance provider','text'],['reference','Claim reference','text'],['status','Status',['Draft','Submitted','Approved','Rejected']]],
  expenses:[['description','Description','text'],['category','Category','text'],['amount','Amount (USD)','number'],['date','Date','date']],
  stock_usage:[['item_id','Inventory item','inventory'],['quantity','Quantity used','number'],['used_on','Usage date','date']],
  medications:[['name','Medication','text'],['strength','Strength','text'],['form','Form',['Tablet','Capsule','Liquid','Injection','Topical','Sachet','Other']],['unit_price','Unit price (USD)','number'],['stock_quantity','On-hand quantity','number'],['reorder_level','Reorder level','number'],['status','Catalog status',['Active','Inactive']]],
  prescriptions:[['patient_id','Patient','patients'],['doctor_id','Prescribing doctor','doctors'],['medication_id','Medication','medications'],['dose','Dose','text'],['frequency','Frequency','text'],['duration_days','Duration (days)','number'],['quantity','Quantity','number'],['prescribed_on','Prescription date','date'],['status','Prescription status',['Active','Cancelled']],['instructions','Instructions','text',true]]
};
const extraLabels = {
  departments:'Departments',staff:'Staff',shifts:'Duty roster',attendance:'Attendance',doctor_schedules:'Doctor schedules',
  beds:'Beds',stays:'Admissions & discharge',queue:'Waiting queue',transport:'Ambulance bookings',payments:'Payments',
  claims:'Insurance claims',expenses:'Expenses',stock_usage:'Stock usage',medications:'Medication catalog',prescriptions:'Prescriptions'
};
const extraSingular = {
  departments:'department',staff:'staff member',shifts:'shift',attendance:'attendance record',doctor_schedules:'schedule',
  beds:'bed',stays:'stay',queue:'queue ticket',transport:'booking',payments:'payment',claims:'claim',expenses:'expense',stock_usage:'usage record',medications:'medication',prescriptions:'prescription'
};
const referenceTypes = {
  department_id:'departments',staff_id:'staff',doctor_id:'doctors',room_id:'rooms',bed_id:'beds',
  patient_id:'patients',appointment_id:'appointments',bill_id:'bills',item_id:'inventory',medication_id:'medications'
};
function recordLabel(kind,r) {
  if (!r) return 'Unknown';
  if (kind === 'appointments') return nameOf('patients',r.patient_id) + ' · ' + r.date + ' ' + r.time;
  if (kind === 'bills') return 'Bill #' + r.id + ' · ' + r.description;
  if (kind === 'rooms') return 'Room ' + r.number;
  if (kind === 'beds') return r.label;
  if (kind === 'medications') return r.name + ' · ' + r.strength;
  return r.name || ('#' + r.id);
}
function extraCell(key,r) {
  const value = r[key];
  if (value === null || value === undefined || value === '') return '—';
  if (page === 'prescriptions' && key === 'patient_id') return escapeHTML(r.patient_name + ' (#' + value + ')');
  if (page === 'prescriptions' && key === 'doctor_id') return escapeHTML(r.doctor_name);
  if (page === 'prescriptions' && key === 'medication_id') return escapeHTML(r.medication_name + ' · ' + r.medication_strength);
  if (page === 'medications' && key === 'stock_quantity') return value + (r.status === 'Active' && value <= r.reorder_level ? ' ' + badge('Low stock') : '');
  if (referenceTypes[key]) return escapeHTML(recordLabel(referenceTypes[key],lookup(referenceTypes[key],value)));
  if (['amount','unit_price'].includes(key)) return money(value);
  if (['date','admitted_on','discharged_on','paid_on','used_on','prescribed_on'].includes(key)) return prettyDate(value);
  if (['time','start_time','end_time','check_in','check_out'].includes(key)) return prettyTime(value);
  if (['status','condition'].includes(key)) return badge(value);
  return escapeHTML(value);
}
function extraRow(r) {
  const cells = extraSpecs[page].map(([key]) => extraCell(key,r));
  if (page === 'queue') cells.unshift('#' + r.ticket_number + ' · ' + prettyDate(r.ticket_date));
  if (page === 'beds') {
    const occupied = records.stays.some(s => s.bed_id === r.id && s.admitted_on <= today() && (!s.discharged_on || s.discharged_on >= today()));
    cells.push(occupied ? badge('Occupied') : badge(r.condition === 'Ready' ? 'Available' : 'Maintenance'));
  }
  return [...cells,actions(r)];
}
let calendarMonth = new Date(new Date().getFullYear(),new Date().getMonth(),1);
let calendarDay = '', extraData = null, slotResults = null;
function calendarPage() {
  if (!calendarDay) calendarDay = today();
  const year = calendarMonth.getFullYear(), month = calendarMonth.getMonth();
  const start = new Date(year,month,1).getDay(), days = new Date(year,month+1,0).getDate();
  const cells = Array.from({length:start},() => '<div class="cal-blank"></div>');
  for (let day=1; day<=days; day++) {
    const date = localDate(new Date(year,month,day));
    const count = records.appointments.filter(a => a.date === date && a.status !== 'Cancelled').length;
    cells.push('<button class="cal-day' + (date === calendarDay ? ' selected' : '') + '" data-cal-day="' + date + '">' +
      '<strong>' + day + '</strong>' + (count ? '<span>' + count + ' visits</span>' : '') + '</button>');
  }
  const visits = records.appointments.filter(a => a.date === calendarDay).sort((a,b) => a.time.localeCompare(b.time));
  return '<div class="page-heading"><div><h1>Appointment calendar</h1><p>Browse monthly visits.</p></div></div>' +
    '<section class="panel"><div class="panel-head"><button class="secondary" data-month="-1">Previous</button><h2>' +
    calendarMonth.toLocaleDateString(undefined,{month:'long',year:'numeric'}) + '</h2><button class="secondary" data-month="1">Next</button></div>' +
    '<div class="calendar-grid">' + ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].map(d => '<div class="cal-label">' + d + '</div>').join('') +
    cells.join('') + '</div></section><section class="panel operations-panel"><div class="panel-head"><h2>' + prettyDate(calendarDay) +
    '</h2></div>' + table(['Time','Patient','Doctor','Status','Edit'],visits.map(a => [prettyTime(a.time),
      escapeHTML(nameOf('patients',a.patient_id)),escapeHTML(nameOf('doctors',a.doctor_id)),badge(a.status),
      '<button class="icon-button" data-cal-edit="' + a.id + '" aria-label="Edit appointment">' + icon('edit') + '</button>'])) + '</section>';
}
function notificationsPage() {
  if (!extraData) return loadingExtra('Notification center','Upcoming visits and stock alerts.');
  return '<div class="page-heading"><div><h1>Notification center</h1><p>Next 24 hours and low-stock alerts.</p></div></div>' +
    '<section class="panel"><div class="panel-head"><h2>Upcoming appointments</h2></div><div class="chart-body">' +
    (extraData.upcoming.length ? extraData.upcoming.map(a => '<p>' + prettyDate(a.date) + ' · ' + prettyTime(a.time) +
      ' · Appointment #' + a.id + '</p>').join('') : '<p class="subtext">No upcoming appointments.</p>') +
    '</div></section><section class="panel operations-panel"><div class="panel-head"><h2>Low stock</h2></div><div class="chart-body">' +
    (extraData.low_stock.length ? extraData.low_stock.map(r => '<p>' + escapeHTML(r.name) + ' · ' + r.quantity + ' ' +
      escapeHTML(r.unit) + '</p>').join('') : '<p class="subtext">No low-stock items.</p>') +
    '<button class="link-button" data-page="inventory">Manage inventory ' + icon('arrow') + '</button></div></section>' +
    (canPage('medications') ? '<section class="panel operations-panel"><div class="panel-head"><h2>Medication stock alerts</h2></div><div class="chart-body">' +
      ((extraData.medication_low_stock || []).length ? extraData.medication_low_stock.map(m => '<p>' + escapeHTML(m.name) + ' · ' + escapeHTML(m.strength) + ' · ' + m.stock_quantity + ' left (reorder at ' + m.reorder_level + ')</p>').join('') : '<p class="subtext">No low medication stock.</p>') +
      '<button class="link-button" data-page="medications">Manage medication catalog ' + icon('arrow') + '</button></div></section>' : '');
}
function loadingExtra(title,description) {
  return '<div class="page-heading"><div><h1>' + title + '</h1><p>' + description + '</p></div></div><div class="panel empty">' +
    (extraData === false ? 'Unable to load data. Reopen this page to retry.' : 'Loading…') + '</div>';
}
function insightsPage() {
  if (!extraData) return loadingExtra('Forecasts','Historical estimates for operations.');
  return '<div class="page-heading"><div><h1>Forecasts</h1><p>Estimates use recent history and are not guarantees.</p></div></div>' +
    '<button class="secondary forecast-ai" data-ai-prompt="Explain the appointment demand and inventory forecasts.">Explain forecasts with AI</button>' +
    '<div class="report-grid"><section class="panel"><div class="panel-head"><h2>Appointment demand</h2></div><div class="chart-body">' +
    extraData.demand.map(r => '<p>' + prettyDate(r.date) + ' · ' + (r.estimate === null ? 'Insufficient history' : r.estimate + ' visits') + '</p>').join('') +
    '</div></section><section class="panel"><div class="panel-head"><h2>Inventory forecast</h2></div><div class="chart-body">' +
    extraData.inventory.map(r => '<p>' + escapeHTML(r.name) + ' · ' + (r.days_left === null ? 'Insufficient history' :
      r.days_left + ' days left · ' + r.days_to_reorder + ' days to reorder') + '</p>').join('') +
    '</div></section></div>';
}
function schedulingPage() {
  const selected = slotResults;
  return '<div class="page-heading"><div><h1>Appointment suggestions</h1><p>Find open times from doctor schedules.</p></div></div>' +
    '<section class="panel"><div class="ai-body"><form id="slots-form" class="fields">' +
    '<label class="field">Doctor<select name="doctor_id" required><option value="">Select doctor</option>' +
    records.doctors.map(d => '<option value="' + d.id + '"' + (String(selected?.doctor_id) === String(d.id) ? ' selected' : '') + '>' + escapeHTML(d.name) + '</option>').join('') +
    '</select></label><label class="field">Date<input name="date" type="date" value="' + (selected?.date || today()) + '" required></label>' +
    '<button class="primary">Find open slots</button></form>' +
    (selected ? '<div><h2>Available times</h2><p>' + (selected.slots.length ? selected.slots.map(prettyTime).join(' · ') : 'No open slots.') +
      '</p><button class="secondary" data-explain-slots>Ask AI for a suggestion</button><p id="slot-explanation" aria-live="polite"></p></div>' : '') +
    '<p class="ai-notice">AI explanations send the date and available times to OpenAI. Confirm bookings in Appointments.</p></div></section>';
}
