const paths = {
  overview:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  patients:'<path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="4"/><path d="M20 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
  appointments:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18M8 14h3M8 17h6"/>',
  doctors:'<path d="M4 3v5a6 6 0 0 0 12 0V3M3 3h3M14 3h3M10 14v2a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="12" r="2"/>',
  bills:'<path d="M5 3h14v18l-3-2-4 2-4-2-3 2zM8 8h8M8 12h8M8 16h4"/>',
  hospital:'<path d="M4 21V7h5V3h10v18M2 21h20M9 21v-5h5v5M12 7h4M14 5v4M7 11v2M17 11v2"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  arrow:'<path d="M5 12h14M13 6l6 6-6 6"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  wallet:'<rect x="3" y="5" width="18" height="15" rx="3"/><path d="M3 9h18M16 14h3"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  edit:'<path d="m14 5 5 5M4 20l5-1 11-11a2.8 2.8 0 0 0-4-4L5 15z"/>',
  trash:'<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7"/>',
  close:'<path d="m6 6 12 12M18 6 6 18"/>',
  menu:'<path d="M3 6h18M3 12h18M3 18h18"/>'
};
paths.assistant = '<path d="m12 2 2.3 6.7L21 11l-6.7 2.3L12 20l-2.3-6.7L3 11l6.7-2.3zM19 2v4M17 4h4"/>';
paths.rooms = '<path d="M3 19V6M3 14h18v5M3 10h15a3 3 0 0 1 3 3v1M6 10V7h5v3M3 19v2M21 19v2"/>';
paths.inventory = '<path d="m3 7 9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5"/>';
paths.reports = '<path d="M4 3v18h17M8 16v-5M13 16V6M18 16V9"/>';
paths.audit = paths.reports;
for (const key of Object.keys(extraSpecs)) paths[key] = paths.reports;
for (const key of ['calendar','notifications','forecasts','scheduling']) paths[key] = paths.appointments;
const icon = name => '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">' + (paths[name] || '') + '</svg>';
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const labels = {overview:'Overview',patients:'Patients',appointments:'Appointments',doctors:'Doctors',bills:'Billing',rooms:'Rooms',inventory:'Inventory',reports:'Reports',assistant:'AI assistant',
  ...extraLabels,calendar:'Calendar',notifications:'Notifications',forecasts:'Forecasts',scheduling:'Slot suggestions',users:'Staff accounts',audit:'Activity log'};
const singular = {patients:'patient',appointments:'appointment',doctors:'doctor',bills:'bill',rooms:'room',inventory:'item',...extraSingular};
const resources = ['patients','appointments','doctors','bills','rooms','inventory',...Object.keys(extraSpecs)];
let records = Object.fromEntries(resources.map(r => [r,[]]));
let page = 'overview', query = '', filter = '', dateFilter = '', toastTimer;
let reportData = null;
let auditData = null;
let aiConfigured = null, aiMessages = [], aiBusy = false, aiDraft = '', aiLanguage = 'English';
let currentUser = null, userRecords = [];
const rolePages = {
  admin:['*'],
  receptionist:['overview','patients','doctors','appointments','rooms','beds','stays','queue','transport','calendar','scheduling','notifications'],
  clinician:['overview','patients','doctors','appointments','departments','doctor_schedules','rooms','beds','stays','queue','calendar','scheduling','medications','prescriptions'],
  billing:['overview','patients','bills','payments','claims','expenses','departments','reports'],
  inventory:['overview','inventory','stock_usage','notifications','forecasts','medications','prescriptions']
};
const roleResources = {
  admin:resources,
  receptionist:['patients','doctors','appointments','rooms','departments','doctor_schedules','beds','stays','queue','transport'],
  clinician:['patients','doctors','appointments','departments','doctor_schedules','rooms','beds','stays','queue','medications','prescriptions'],
  billing:['patients','bills','departments','payments','claims','expenses'],
  inventory:['inventory','stock_usage','medications','prescriptions']
};
const canPage = target => Boolean(currentUser && (rolePages[currentUser.role]?.includes('*') || rolePages[currentUser.role]?.includes(target)));
const localDate = d => d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
const today = () => localDate(new Date());
const prettyDate = value => new Date(value + 'T12:00:00').toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'});
const prettyTime = value => { const [h,m] = value.split(':').map(Number); return (h%12 || 12) + ':' + String(m).padStart(2,'0') + (h<12?' AM':' PM'); };
const money = value => new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(value);
const lookup = (kind,id) => records[kind].find(r => r.id === Number(id));
const nameOf = (kind,id) => lookup(kind,id)?.name || 'Unknown';
function toast(message) {
  const el = document.getElementById('toast');
  el.textContent = message; el.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('show'), 3000);
}
async function api(path, options={}) {
  const response = await fetch('/api/' + path, { ...options, headers:{'Content-Type':'application/json',...options.headers} });
  const data = await response.json();
  if (response.status === 401 && currentUser && path !== 'auth/login') {
    currentUser = null;
    showLogin(true,'Your session ended. Please sign in again.');
  }
  if (!response.ok) throw new Error(data.error || 'Unable to complete the request.');
  return data;
}
async function refresh() {
  const allowed = roleResources[currentUser.role] || [];
  resources.forEach(r => { if (!allowed.includes(r)) records[r] = []; });
  const data = await Promise.all(allowed.map(r => api(r)));
  allowed.forEach((r,i) => records[r] = data[i]);
}
function avatar(name) {
  const clean = name.replace(/^Dr\.\s*/,'');
  const initials = clean.split(/\s+/).slice(0,2).map(s => s[0] || '').join('').toUpperCase();
  const tones = ['tone-teal','tone-blue','tone-purple','tone-amber'];
  const index = [...clean].reduce((a,c) => a+c.charCodeAt(0),0) % tones.length;
  return '<span class="avatar ' + tones[index] + '">' + escapeHTML(initials) + '</span>';
}
function person(name,meta='') {
  return '<div class="person">' + avatar(name) + '<div><div class="person-name">' + escapeHTML(name) + '</div>' +
    (meta ? '<div class="person-meta">' + escapeHTML(meta) + '</div>' : '') + '</div></div>';
}
function badge(status) {
  const tone = {'Confirmed':'blue','Pending':'wait','Completed':'good','Cancelled':'red','On duty':'good','Off duty':'gray','Paid':'good','Unpaid':'wait',
    'Available':'good','Occupied':'blue','Maintenance':'wait','Low stock':'wait','In stock':'good'}[status] || 'gray';
  return '<span class="badge badge-' + tone + '">' + escapeHTML(status) + '</span>';
}
function art() {
  return '<svg class="hero-art" viewBox="0 0 340 190" preserveAspectRatio="xMidYMid slice" aria-hidden="true">' +
    '<defs><linearGradient id="cross" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#e4fff4"/><stop offset="1" stop-color="#8bdac9"/></linearGradient>' +
    '<pattern id="dots" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#d1f9e9" opacity=".35"/></pattern></defs>' +
    '<rect x="0" y="0" width="340" height="190" fill="url(#dots)" opacity=".65"/>' +
    '<g fill="none" stroke="#baf1df" opacity=".26"><circle cx="190" cy="95" r="50"/><circle cx="190" cy="95" r="75"/><circle cx="190" cy="95" r="101"/>' +
    '<ellipse cx="190" cy="95" rx="128" ry="37" transform="rotate(-23 190 95)"/></g>' +
    '<path d="M174 49h30v31h31v30h-31v31h-30v-31h-31V80h31z" fill="#075f59" opacity=".35" transform="translate(6 7)"/>' +
    '<path d="M174 49h30v31h31v30h-31v31h-30v-31h-31V80h31z" fill="url(#cross)" stroke="#d0fff0" stroke-width="1.5" stroke-linejoin="round"/>' +
    '<circle cx="95" cy="114" r="4" fill="#a6e8d3"/><circle cx="275" cy="42" r="5" fill="#a6e8d3"/><circle cx="259" cy="150" r="3" fill="#d3fff0"/></svg>';
}
function stat(label,value,note,symbol,tone) {
  return '<div class="stat"><div class="stat-icon tone-' + tone + '">' + icon(symbol) + '</div><div class="stat-label">' + label +
    '</div><div class="stat-value">' + value + '</div><div class="stat-note">' + note + '</div></div>';
}
function table(headers, rows) {
  return '<div class="table-wrap"><table><thead><tr>' + headers.map(h => '<th>' + h + '</th>').join('') +
    '</tr></thead><tbody>' + (rows.length ? rows.map(row => '<tr>' + row.map(c => '<td>' + c + '</td>').join('') + '</tr>').join('') :
      '<tr><td colspan="' + headers.length + '" class="empty">No records found.</td></tr>') + '</tbody></table></div>';
}
function dashboard() {
  const todays = records.appointments.filter(a => a.date === today()).sort((a,b) => a.time.localeCompare(b.time));
  const onDuty = records.doctors.filter(d => d.availability === 'On duty');
  const unpaid = records.bills.filter(b => b.status === 'Unpaid').reduce((sum,b) => sum + b.amount,0);
  const rows = todays.slice(0,5).map(a => [person(nameOf('patients',a.patient_id)),escapeHTML(nameOf('doctors',a.doctor_id)),prettyTime(a.time),badge(a.status)]);
  const stats = [
    canPage('patients') && stat('Total patients',records.patients.length,'Registered patients','patients','teal'),
    canPage('appointments') && stat("Today's appointments",todays.length,'Scheduled for today','appointments','blue'),
    canPage('doctors') && stat('Doctors on duty',onDuty.length,'Currently available','doctors','purple'),
    canPage('bills') && stat('Outstanding bills',money(unpaid),'Unpaid balance','wallet','amber'),
    canPage('rooms') && stat('Available rooms',records.rooms.filter(r => r.status==='Available').length,'Ready for use','rooms','teal'),
    canPage('inventory') && stat('Low-stock items',records.inventory.filter(r => r.quantity<=r.reorder_level).length,'Need attention','inventory','amber')
  ].filter(Boolean).join('');
  const visits = canPage('appointments') && canPage('patients') && canPage('doctors');
  const doctors = canPage('doctors');
  const roomCard = canPage('rooms') ? '<div><strong>' + records.rooms.filter(r => r.status === 'Available').length + ' rooms available</strong><button class="link-button" data-page="rooms">Manage rooms ' + icon('arrow') + '</button></div>' : '';
  const stockCard = canPage('inventory') ? '<div><strong>' + records.inventory.filter(r => r.quantity <= r.reorder_level).length + ' low-stock items</strong><button class="link-button" data-page="inventory">Manage inventory ' + icon('arrow') + '</button></div>' : '';
  return '<section class="hero"><div class="hero-content"><div class="eyebrow">Hospital overview</div><h1>Welcome, ' + escapeHTML(currentUser.full_name.split(' ')[0]) + '</h1><p>Your hospital activity at a glance.</p></div>' + art() + '</section>' +
    '<section class="stats">' + stats + '</section>' +
    ((visits || doctors) ? '<div class="dashboard-grid">' +
      (visits ? '<section class="panel"><div class="panel-head"><div><h2>Today’s appointments</h2><p>' + prettyDate(today()) + '</p></div><button class="link-button" data-page="appointments">View all ' + icon('arrow') + '</button></div>' + table(['Patient','Doctor','Time','Status'],rows) + '</section>' : '') +
      (doctors ? '<section class="panel"><div class="panel-head"><div><h2>Doctors on duty</h2><p>Available staff</p></div></div><div class="doctor-list">' +
      (onDuty.length ? onDuty.map(d => '<div class="doctor-row">' + avatar(d.name) + '<div><div class="person-name">' + escapeHTML(d.name) + '</div><div class="person-meta">' + escapeHTML(d.specialty) + '</div></div><span class="duty-dot"></span></div>').join('') : '<div class="empty">No doctors on duty.</div>') +
      '</div><div class="panel-foot"><button class="link-button" data-page="doctors">View doctors ' + icon('arrow') + '</button></div></section>' : '') + '</div>' : '') +
    ((roomCard || stockCard) ? '<section class="panel operations-panel"><div class="panel-head"><div><h2>Operations</h2><p>Room and supply overview</p></div></div><div class="operations-grid">' + roomCard + stockCard + '</div></section>' : '');
}
const columns = {
  patients:['Patient','Age','Gender','Blood group','Phone','Actions'],
  doctors:['Doctor','Specialty','Phone','Availability','Actions'],
  appointments:['Patient','Doctor','Date','Time','Status','Actions'],
  bills:['Patient','Description','Amount','Status','Actions'],
  rooms:['Room','Floor','Type','Status','Actions'],
  inventory:['Item','Category','Quantity','Reorder level','Status','Actions']
};
const descriptions = {
  patients:'Manage registered patient records.',doctors:'Manage doctors and their availability.',
  appointments:'Schedule and manage patient visits.',bills:'Track patient charges and payments.',
  rooms:'Track room availability and maintenance.',inventory:'Track supplies and low-stock items.',
  medications:'Manage medication prices and pharmacy stock.',prescriptions:'Create prescriptions and dispense approved medication.'
};
function actions(r) {
  if (page === 'prescriptions') {
    const canEdit = ['admin','clinician'].includes(currentUser.role) && r.status === 'Active';
    const canDispense = ['admin','inventory'].includes(currentUser.role) && r.status === 'Active';
    return '<div class="row-actions">' + (canEdit ? '<button class="icon-button" data-edit="' + r.id + '" aria-label="Edit prescription" title="Edit">' + icon('edit') + '</button>' : '') +
      (canDispense ? '<button class="secondary" data-dispense="' + r.id + '">Dispense</button>' : '') + '</div>';
  }
  if (page === 'medications' && currentUser.role === 'clinician') return '<span class="subtext">View only</span>';
  return '<div class="row-actions">' + (page === 'bills' ? '<a class="icon-button" href="/api/bills/' + r.id + '/invoice.pdf" download title="Download invoice" aria-label="Download invoice">PDF</a>' +
    '<button class="icon-button" data-pay-bill="' + r.id + '" title="Record payment">Pay</button>' : '') +
    '<button class="icon-button" data-edit="' + r.id + '" aria-label="Edit record" title="Edit">' + icon('edit') +
    '</button><button class="icon-button" data-delete="' + r.id + '" aria-label="Delete record" title="Delete">' + icon('trash') + '</button></div>';
}
function rowFor(r) {
  if (extraSpecs[page]) return extraRow(r);
  if (page === 'patients') return [person(r.name,'Patient #' + r.id),r.age,escapeHTML(r.gender),escapeHTML(r.blood_group),escapeHTML(r.phone),actions(r)];
  if (page === 'doctors') return [person(r.name),escapeHTML(r.specialty),escapeHTML(r.phone),badge(r.availability),actions(r)];
  if (page === 'appointments') return [person(nameOf('patients',r.patient_id)),escapeHTML(nameOf('doctors',r.doctor_id)),prettyDate(r.date),prettyTime(r.time),badge(r.status),actions(r)];
  if (page === 'rooms') return [escapeHTML(r.number),r.floor,escapeHTML(r.room_type),badge(r.status),actions(r)];
  if (page === 'inventory') return [escapeHTML(r.name),escapeHTML(r.category),r.quantity + ' ' + escapeHTML(r.unit),r.reorder_level,
    badge(r.quantity <= r.reorder_level ? 'Low stock' : 'In stock'),actions(r)];
  const paid = records.payments.filter(p => p.bill_id === r.id).reduce((sum,p) => sum+p.amount,0);
  return [person(nameOf('patients',r.patient_id)),escapeHTML(r.description),money(r.amount),
    badge(paid > 0 && paid < r.amount ? 'Partially paid' : r.status),actions(r)];
}
function listTable() {
  const rows = records[page].filter(r => {
    const searchable = Object.values(r).join(' ') + Object.entries(referenceTypes).filter(([key]) => r[key])
      .map(([key,kind]) => ' ' + recordLabel(kind,lookup(kind,r[key]))).join('');
    const status = page === 'inventory' ? (r.quantity <= r.reorder_level ? 'Low stock' : 'In stock') :
      page === 'medications' ? (r.status !== 'Active' ? 'Inactive' : r.stock_quantity <= r.reorder_level ? 'Low stock' : 'Active') : (r.status || r.availability);
    return searchable.toLowerCase().includes(query.toLowerCase()) && (!filter || status === filter) &&
      (!dateFilter || r.date === dateFilter);
  }).map(rowFor);
  const cols = extraSpecs[page] ? [
    ...(page === 'queue' ? ['Ticket'] : []),...extraSpecs[page].map(s => s[1]),
    ...(page === 'beds' ? ['Availability'] : []),'Actions'
  ] : columns[page];
  return table(cols,rows);
}
function listPage() {
  const filters = page === 'appointments' ? ['Confirmed','Pending','Completed','Cancelled'] :
    page === 'doctors' ? ['On duty','Off duty'] : page === 'bills' ? ['Paid','Unpaid'] :
    page === 'rooms' ? ['Available','Occupied','Maintenance'] : page === 'inventory' ? ['Low stock','In stock'] :
    page === 'medications' ? ['Active','Inactive','Low stock'] : page === 'prescriptions' ? ['Active','Dispensed','Cancelled'] : [];
  const canAdd = page === 'medications' ? ['admin','inventory'].includes(currentUser.role) :
    page === 'prescriptions' ? ['admin','clinician'].includes(currentUser.role) : true;
  return '<div class="page-heading"><div><h1>' + labels[page] + '</h1><p>' + (descriptions[page] || 'Manage ' + labels[page].toLowerCase() + ' records.') + '</p></div>' +
    (canAdd ? '<button class="primary" data-add>' + icon('plus') + ' Add ' + singular[page] + '</button>' : '') + '</div>' +
    '<section class="panel"><div class="toolbar"><label class="search">' + icon('search') +
    '<input id="search" aria-label="Search records" placeholder="Search ' + labels[page].toLowerCase() + '" value="' + escapeHTML(query) + '"></label>' +
    (filters.length ? '<select id="filter" aria-label="Filter by status"><option value="">All statuses</option>' +
      filters.map(f => '<option' + (f === filter ? ' selected' : '') + '>' + f + '</option>').join('') + '</select>' : '') +
    (page === 'appointments' ? '<label class="date-filter">Date <input id="date-filter" type="date" value="' + escapeHTML(dateFilter) + '"></label>' : '') +
    '</div><div id="list-table">' + listTable() + '</div></section>';
}
function render() {
  const navItem = r =>
    '<button class="nav-item' + (r === page ? ' active' : '') + '" data-page="' + r + '"' + (r === page ? ' aria-current="page"' : '') + '>' + icon(r) + labels[r] + '</button>';
  const primary = ['overview','patients','appointments','doctors','bills','rooms','inventory','reports','assistant','audit'];
  const more = ['calendar','scheduling','notifications','forecasts',...Object.keys(extraSpecs)];
  document.getElementById('navigation').innerHTML = primary.filter(canPage).map(navItem).join('') +
    (currentUser.role === 'admin' ? navItem('users') : '') +
    (more.some(canPage) ? '<details class="more-nav"' + (more.includes(page) ? ' open' : '') + '><summary>More modules</summary>' + more.filter(canPage).map(navItem).join('') + '</details>' : '');
  document.getElementById('crumb').textContent = labels[page];
  const special = {overview:dashboard,assistant:assistantPage,reports:reportsPage,audit:auditPage,calendar:calendarPage,
    notifications:notificationsPage,forecasts:insightsPage,scheduling:schedulingPage,users:usersPage};
  document.getElementById('main').innerHTML = special[page] ? special[page]() : listPage();
}
function navigate(target) {
  if (!labels[target] || (target !== 'users' && !canPage(target)) || (target === 'users' && currentUser.role !== 'admin')) return;
  page = target; query = ''; filter = ''; dateFilter = '';
  if (target === 'notifications' || target === 'forecasts') extraData = null;
  if (target === 'reports') reportData = null;
  if (target === 'scheduling') slotResults = null;
  if (target === 'audit') {
    auditData = null; render();
    api('audit').then(data => { auditData = data; if (page === 'audit') render(); })
      .catch(() => { auditData = false; if (page === 'audit') render(); });
  }
  document.getElementById('sidebar').classList.remove('open'); render(); window.scrollTo(0,0);
  if (target === 'assistant') {
    api('assistant/status').then(s => { aiConfigured = s.configured; if (page === 'assistant') render(); })
      .catch(() => { if (page === 'assistant') toast('Unable to check AI status.'); });
  }
  if (target === 'reports') {
    reportData = null; render();
    Promise.all([api('reports/summary'),api('analytics')]).then(([data,analytics]) => { reportData = {...data,analytics}; if (page === 'reports') render(); })
      .catch(() => { if (page === 'reports') { reportData = false; render(); } });
  }
  if (target === 'notifications' || target === 'forecasts') {
    extraData = null; render();
    api(target === 'notifications' ? 'notifications' : 'insights').then(data => {
      if (page === target) { extraData = data; render(); }
    }).catch(() => { if (page === target) { extraData = false; render(); } });
  }
  if (target === 'scheduling') { slotResults = null; render(); }
  if (target === 'users') {
    userRecords = null; render();
    api('users').then(data => { userRecords = data; if (page==='users') render(); })
      .catch(() => { userRecords = false; if (page==='users') render(); });
  }
}
function usersPage() {
  const heading = '<div class="page-heading"><div><h1>Staff accounts</h1><p>Create accounts and assign a staff role.</p></div>' +
    '<button class="primary" data-add-user>Add staff account</button></div>';
  if (userRecords === null) return heading + '<section class="panel empty">Loading accounts…</section>';
  if (userRecords === false) return heading + '<section class="panel empty">Unable to load staff accounts.</section>';
  const rows = userRecords.map(u => [escapeHTML(u.full_name),escapeHTML(u.username),escapeHTML(u.role),
    u.active ? badge('Active') : badge('Inactive'),
    '<div class="row-actions"><button class="secondary" data-edit-user="' + u.id + '">Edit</button>' +
      (u.id === currentUser.id ? 'Current account' : '<button class="secondary" data-reset-user="' + u.id + '">Reset password</button>' +
      '<button class="secondary" data-toggle-user="' + u.id + '" data-active="' + u.active + '">' + (u.active ? 'Deactivate' : 'Activate') + '</button>') + '</div>']);
  return heading + '<section class="panel">' + table(['Name','Username','Role','Status','Access'],rows) +
    '<div class="chart-body"><p>Passwords are set when an account is created. Administrators can reset another staff member’s password here.</p></div></section>';
}
function auditPage() {
  const heading = '<div class="page-heading"><div><h1>Activity log</h1><p>Recent staff sign-ins and record changes. Record contents are not stored here.</p></div></div>';
  if (auditData === null) return heading + '<section class="panel empty">Loading activity…</section>';
  if (auditData === false) return heading + '<section class="panel empty">Unable to load activity. Open Activity log to retry.</section>';
  const rows = auditData.map(entry => {
    const time = new Date(entry.occurred_at);
    const shownTime = Number.isNaN(time.getTime()) ? entry.occurred_at : time.toLocaleString();
    return [escapeHTML(shownTime),escapeHTML(entry.actor_name),escapeHTML(entry.actor_role),
      escapeHTML(entry.action),escapeHTML(entry.entity),entry.entity_id == null ? '—' : escapeHTML(entry.entity_id)];
  });
  return heading + '<section class="panel">' + table(['Time','Staff member','Role','Action','Area','Record ID'],rows) +
    '<div class="panel-foot">Showing up to 500 recent actions.</div></section>';
}
function showLogin(configured, message='') {
  document.body.classList.add('auth-required');
  document.getElementById('main').innerHTML = '<section class="login-card"><div class="brand-mark login-mark"><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M16 5h8v11h11v8H24v11h-8V24H5v-8h11z" fill="currentColor"/></svg></div>' +
    '<h1>Sign in to MedFlow</h1><p class="subtext">' + (configured ? 'Enter your staff account details.' : 'Set up the first administrator account to continue.') + '</p>' +
    (!configured ? '<div class="ai-setup">In PowerShell, set MEDFLOW_ADMIN_USERNAME and MEDFLOW_ADMIN_PASSWORD, then restart MedFlow. Use a password with at least 12 characters.</div>' : '') +
    '<form id="login-form"><label class="field">Username<input name="username" autocomplete="username" required></label>' +
    '<label class="field">Password<input name="password" type="password" autocomplete="current-password" required></label>' +
    '<div class="form-error" id="login-error" role="alert">' + escapeHTML(message) + '</div>' +
    '<button class="primary" type="submit"' + (configured ? '' : ' disabled') + '>Sign in</button></form></section>';
}
function updateUserHeader() {
  document.getElementById('signed-in-name').textContent = currentUser.full_name;
  document.getElementById('signed-in-role').textContent = currentUser.role.charAt(0).toUpperCase() + currentUser.role.slice(1);
  document.getElementById('admin-avatar').textContent = currentUser.full_name.split(/\s+/).slice(0,2).map(w => w[0]).join('').toUpperCase();
}
async function startApp() {
  document.body.classList.add('auth-required');
  let status;
  try { status = await api('auth/status'); }
  catch (_) { return showLogin(false,'MedFlow could not connect to the server. Restart it and try again.'); }
  try {
    const session = await api('auth/me');
    currentUser = session.user;
  } catch (_) {
    return showLogin(status.configured);
  }
  document.body.classList.remove('auth-required');
  updateUserHeader();
  try { await refresh(); render(); }
  catch (err) { currentUser = null; document.body.classList.add('auth-required'); showLogin(status.configured,err.message); }
}
function reportsPage() {
  const heading = '<div class="page-heading"><div><h1>Reports</h1><p>Hospital activity and financial totals.</p></div>' +
    '<div class="row-actions"><a class="secondary" href="/api/reports/export.csv" download>CSV</a>' +
    '<a class="primary" href="/api/exports/workbook.xlsx" download>Excel</a>' +
    (currentUser.role === 'admin' ? '<button class="secondary" data-ai-prompt="Summarize monthly revenue and unpaid balances.">AI billing summary</button>' : '') + '</div></div>';
  if (reportData === null) return heading + '<div class="panel empty">Loading reports…</div>';
  if (!reportData) return heading + '<div class="panel empty">Unable to load reports. Open Reports to retry.</div>';
  function chart(title, rows, field, format, label='status') {
    const max = Math.max(1,...rows.map(r => r[field]));
    return '<section class="panel"><div class="panel-head"><h2>' + title + '</h2></div><div class="chart-body">' +
      (rows.length ? rows.map(r => '<div class="chart-row"><div><span>' + escapeHTML(r[label]) + '</span><strong>' + format(r[field]) +
        '</strong></div><div class="bar-track"><div class="bar-fill" style="width:' + (100*r[field]/max) + '%"></div></div></div>').join('') :
        '<p class="subtext">No data yet.</p>') + '</div></section>';
  }
  return heading + '<div class="report-grid">' + chart('Appointments by status',reportData.appointments,'count',String) +
    chart('Billing by status',reportData.billing,'amount',money) + chart('Rooms by status',reportData.rooms,'count',String) +
    chart('Monthly revenue',reportData.analytics.revenue,'amount',money,'month') +
    chart('Department activity',reportData.analytics.departments,'count',String,'name') +
    '<section class="panel"><div class="panel-head"><h2>Low stock</h2></div><div class="chart-body">' +
    (reportData.low_stock.length ? reportData.low_stock.map(r => '<p>' + escapeHTML(r.name) + ' · ' + r.quantity + ' ' +
      escapeHTML(r.unit) + ' (reorder at ' + r.reorder_level + ')</p>').join('') : '<p class="subtext">No low-stock items.</p>') + '</div></section></div>';
}
function assistantPage() {
  const examples = aiExamples;
  return '<div class="page-heading"><div><h1>AI assistant</h1><p>Ask about hospital operations.</p></div></div>' +
    '<section class="panel"><div class="panel-head"><div><h2>Operations assistant</h2><p>Answers use aggregate dashboard totals.</p></div></div>' +
    '<div class="ai-body"><p class="ai-notice">Questions and aggregate totals are sent to OpenAI when you submit. Do not enter patient names or medical details. This assistant does not provide clinical advice.</p>' +
    (aiConfigured === false ? '<p class="ai-setup">To enable AI, set OPENAI_API_KEY in PowerShell and restart the app.</p>' : '') +
    '<div class="ai-examples">' + examples.map((s,i) => '<button class="secondary" data-example="' + i + '">' + escapeHTML(s) + '</button>').join('') + '</div>' +
    '<div class="ai-messages" aria-live="polite">' + aiMessages.map(m => '<div class="ai-message ' + m.role + '"><strong>' +
      (m.role === 'user' ? 'You' : 'Assistant') + '</strong><p>' + escapeHTML(m.text) + '</p></div>').join('') +
      (aiBusy ? '<p class="subtext">Preparing response…</p>' : '') + '</div>' +
    '<form id="ai-form"><label class="field">Language<select id="ai-language">' +
    ['English','Hindi','Kannada'].map(l => '<option' + (l === aiLanguage ? ' selected' : '') + '>' + l + '</option>').join('') + '</select></label>' +
    '<label class="field">Your question<textarea id="ai-question" maxlength="1000" rows="3" required placeholder="Ask an administrative question">' +
    escapeHTML(aiDraft) + '</textarea></label>' +
    '<button class="primary" type="submit"' + (aiConfigured !== true || aiBusy ? ' disabled' : '') + '>Ask assistant</button></form></div></section>';
}
const aiExamples = ['How many appointments are scheduled today?', 'Summarize the unpaid balance.', 'Where are the departments located?', 'Explain the inventory forecast.'];
document.addEventListener('submit', async e => {
  if (e.target.id !== 'ai-form') return;
  e.preventDefault();
  const question = document.getElementById('ai-question').value.trim();
  const language = document.getElementById('ai-language').value;
  if (!question || aiBusy || !aiConfigured) return;
  aiMessages.push({role:'user',text:question}); aiBusy = true; aiDraft = ''; render();
  try {
    const result = await api('assistant',{method:'POST',body:JSON.stringify({question,language})});
    aiMessages.push({role:'assistant',text:result.answer});
  } catch (err) { aiMessages.push({role:'assistant',text:err.message}); }
  finally { aiBusy = false; if (page === 'assistant') render(); }
});
const fieldSpecs = {
  patients:[['name','Full name','text'],['age','Age','number'],['gender','Gender',['Female','Male','Other','Prefer not to say']],['phone','Phone','tel'],['blood_group','Blood group',['O+','O-','A+','A-','B+','B-','AB+','AB-','Unknown']]],
  doctors:[['name','Doctor name','text'],['specialty','Specialty','text'],['phone','Phone','tel'],['availability','Availability',['On duty','Off duty']],['department_id','Department','departments',true]],
  appointments:[['patient_id','Patient','patients'],['doctor_id','Doctor','doctors'],['date','Date','date'],['time','Time','time'],['status','Status',['Confirmed','Pending','Completed','Cancelled']],['reason','Reason','text']],
  bills:[['patient_id','Patient','patients'],['description','Description','text'],['amount','Amount (USD)','number'],['status','Status',['Unpaid','Paid']]],
  rooms:[['number','Room number','text'],['floor','Floor','number'],['room_type','Room type',['General','Private','Shared','Other']],['status','Status',['Available','Occupied','Maintenance']]],
  inventory:[['name','Item name','text'],['category','Category','text'],['quantity','Quantity','number'],['reorder_level','Reorder level','number'],['unit','Unit','text']]
};
function openForm(id, defaults={}) {
  const record = id ? lookup(page,id) : defaults;
  if (!record) return;
  let fields = (extraSpecs[page] || fieldSpecs[page]).map(([key,label,type,optional]) => {
    let value = record[key] ?? (['date','admitted_on','paid_on','used_on','prescribed_on'].includes(key) ? today() :
      (page === 'prescriptions' && key === 'status' ? 'Active' : ''));
    let control;
    if (Array.isArray(type) || resources.includes(type)) {
      const referenceRows = type === 'medications' ? records[type].filter(r => r.status === 'Active' || String(r.id) === String(value)) : records[type];
      const options = Array.isArray(type) ? type.map(s => [s,s]) : referenceRows.map(r => [r.id,recordLabel(type,r)]);
      control = '<select name="' + key + '"' + (optional ? '' : ' required') + '><option value="">' + (optional ? 'None' : 'Select ' + label.toLowerCase()) + '</option>' +
        options.map(([v,t]) => '<option value="' + escapeHTML(v) + '"' + (String(v) === String(value) ? ' selected' : '') + '>' + escapeHTML(t) + '</option>').join('') + '</select>';
    } else {
      const limits = key === 'age' ? ' min="0" max="130" step="1"' : ['amount','unit_price'].includes(key) ? ' min="0" max="100000000" step="0.01"' :
        ['floor','stock_quantity','reorder_level'].includes(key) ? ' min="0" max="100000000" step="1"' :
        ['quantity','duration_days'].includes(key) ? ' min="1" max="100000000" step="1"' : '';
      control = '<input name="' + key + '" type="' + type + '" value="' + escapeHTML(value) + '"' + (optional ? '' : ' required') + limits + '>';
    }
    return '<label class="field">' + label + control + '</label>';
  }).join('');
  if (!id && ['shifts','doctor_schedules'].includes(page)) {
    fields += '<label class="field">Repeat weekly<select name="repeat_weeks">' +
      Array.from({length:12},(_,i) => '<option value="' + (i+1) + '">' + (i+1) + ' week(s)</option>').join('') + '</select></label>';
  }
  const root = document.getElementById('modal-root');
  root.innerHTML = '<div class="overlay"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title"><form id="record-form">' +
    '<div class="modal-head"><h2 id="modal-title">' + (id ? 'Edit ' : 'Add ') + singular[page] + '</h2><button type="button" class="icon-button" data-close aria-label="Close">' + icon('close') + '</button></div>' +
    '<div class="fields">' + fields + '<div class="form-error" id="form-error" role="alert"></div></div>' +
    '<div class="modal-foot"><button type="button" class="secondary" data-close>Cancel</button><button class="primary" type="submit">Save record</button></div></form></section></div>';
  document.getElementById('record-form').addEventListener('submit', async e => {
    e.preventDefault();
    const submit = e.currentTarget.querySelector('[type=submit]'); submit.disabled = true;
    try {
      const data = Object.fromEntries(new FormData(e.currentTarget));
      await api(page + (id ? '/' + id : ''),{method:id ? 'PUT' : 'POST',body:JSON.stringify(data)});
      await refresh(); closeModal(); render(); toast('Record saved.');
    } catch (err) { document.getElementById('form-error').textContent = err.message; submit.disabled = false; }
  });
  root.querySelector('input,select')?.focus();
}
function closeModal() { document.getElementById('modal-root').innerHTML = ''; }
function confirmDelete(id) {
  const root = document.getElementById('modal-root');
  root.innerHTML = '<div class="overlay"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="delete-title">' +
    '<div class="modal-head"><h2 id="delete-title">Delete ' + singular[page] + '?</h2><button class="icon-button" data-close aria-label="Close">' + icon('close') + '</button></div>' +
    '<div class="fields"><p>This permanently removes the record.</p><div class="form-error" id="delete-error" role="alert"></div></div>' +
    '<div class="modal-foot"><button class="secondary" data-close>Cancel</button><button class="danger" id="confirm-delete">Delete record</button></div></section></div>';
  document.getElementById('confirm-delete').addEventListener('click',async e => {
    e.currentTarget.disabled = true;
    try { await api(page + '/' + id,{method:'DELETE'}); await refresh(); closeModal(); render(); toast('Record deleted.'); }
    catch (err) { document.getElementById('delete-error').textContent = err.message; document.getElementById('confirm-delete').disabled = false; }
  });
  root.querySelector('[data-close]').focus();
}
function confirmDispense(id) {
  const record = records.prescriptions.find(r => r.id === Number(id));
  if (!record) return;
  const root = document.getElementById('modal-root');
  root.innerHTML = '<div class="overlay"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="dispense-title">' +
    '<div class="modal-head"><h2 id="dispense-title">Dispense prescription?</h2><button class="icon-button" data-close aria-label="Close">×</button></div>' +
    '<div class="fields"><p><strong>' + escapeHTML(record.patient_name || nameOf('patients',record.patient_id)) + '</strong></p><p>' +
    escapeHTML(record.medication_name + ' · ' + record.medication_strength) + ' · ' + escapeHTML(record.quantity) + ' units</p>' +
    '<p>Dispensing will deduct this quantity from pharmacy stock.</p><div id="dispense-error" class="form-error" role="alert"></div></div>' +
    '<div class="modal-foot"><button type="button" class="secondary" data-close>Cancel</button><button class="primary" id="confirm-dispense" data-confirm-dispense="' + record.id + '">Confirm dispense</button></div></section></div>';
  root.querySelector('[data-close]').focus();
}
document.addEventListener('click',e => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.page) navigate(b.dataset.page);
  else if (b.id === 'signout') {
    api('auth/logout',{method:'POST',body:'{}'}).finally(() => { currentUser = null; records = Object.fromEntries(resources.map(r => [r,[]])); showLogin(true); });
  }
  else if (b.id === 'change-password') {
    document.getElementById('modal-root').innerHTML = '<div class="overlay"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="change-password-title"><form id="change-password-form">' +
      '<div class="modal-head"><h2 id="change-password-title">Change password</h2><button type="button" class="icon-button" data-close aria-label="Close">×</button></div>' +
      '<div class="fields"><label class="field">Current password<input name="current_password" type="password" autocomplete="current-password" required maxlength="256"></label>' +
      '<label class="field">New password<input name="new_password" type="password" autocomplete="new-password" required minlength="12" maxlength="256"></label>' +
      '<label class="field">Confirm new password<input name="confirm_password" type="password" autocomplete="new-password" required minlength="12" maxlength="256"></label>' +
      '<div id="change-password-error" class="form-error" role="alert"></div></div><div class="modal-foot"><button type="button" class="secondary" data-close>Cancel</button>' +
      '<button class="primary">Update password</button></div></form></section></div>';
    document.getElementById('change-password-form')?.querySelector('input')?.focus();
  }
  else if (b.hasAttribute('data-add-user')) {
    document.getElementById('modal-root').innerHTML = '<div class="overlay"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="user-title"><form id="user-form">' +
      '<div class="modal-head"><h2 id="user-title">Add staff account</h2><button type="button" class="icon-button" data-close>×</button></div>' +
      '<div class="fields"><label class="field">Full name<input name="full_name" required maxlength="100"></label>' +
      '<label class="field">Username<input name="username" required minlength="3" maxlength="80" autocomplete="off"></label>' +
      '<label class="field">Role<select name="role" required><option value="receptionist">Receptionist</option><option value="clinician">Clinician</option><option value="billing">Billing</option><option value="inventory">Inventory</option><option value="admin">Administrator</option></select></label>' +
      '<label class="field">Password<input name="password" type="password" required minlength="12" maxlength="256" autocomplete="new-password"></label>' +
      '<div id="user-error" class="form-error" role="alert"></div></div><div class="modal-foot"><button type="button" class="secondary" data-close>Cancel</button><button class="primary">Create account</button></div></form></section></div>';
  }
  else if (b.dataset.toggleUser) {
    const row = userRecords.find(u => u.id === Number(b.dataset.toggleUser));
    if (!row) return;
    api('users/' + row.id,{method:'PUT',body:JSON.stringify({active:row.active ? 0 : 1})})
      .then(() => api('users')).then(data => { userRecords = data; render(); })
      .catch(err => toast(err.message));
  }
  else if (b.dataset.editUser) {
    const row = userRecords.find(u => u.id === Number(b.dataset.editUser));
    if (!row) return;
    const roleOptions = ['admin','receptionist','clinician','billing','inventory'].map(role =>
      '<option value="' + role + '"' + (row.role === role ? ' selected' : '') + '>' + role[0].toUpperCase() + role.slice(1) + '</option>').join('');
    document.getElementById('modal-root').innerHTML = '<div class="overlay"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="edit-user-title"><form id="edit-user-form" data-user-id="' + row.id + '">' +
      '<div class="modal-head"><h2 id="edit-user-title">Edit staff account</h2><button type="button" class="icon-button" data-close>×</button></div>' +
      '<div class="fields"><label class="field">Full name<input name="full_name" required minlength="2" maxlength="100" value="' + escapeHTML(row.full_name) + '"></label>' +
      '<label class="field">Role<select name="role">' + roleOptions + '</select></label>' +
      '<div id="edit-user-error" class="form-error" role="alert"></div></div><div class="modal-foot"><button type="button" class="secondary" data-close>Cancel</button><button class="primary">Save changes</button></div></form></section></div>';
  }
  else if (b.dataset.resetUser) {
    const id = Number(b.dataset.resetUser);
    document.getElementById('modal-root').innerHTML = '<div class="overlay"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="reset-title"><form id="reset-password-form">' +
      '<div class="modal-head"><h2 id="reset-title">Reset staff password</h2><button type="button" class="icon-button" data-close>×</button></div>' +
      '<div class="fields"><label class="field">New password<input name="password" type="password" minlength="12" maxlength="256" required autocomplete="new-password"></label>' +
      '<div id="reset-error" class="form-error" role="alert"></div></div><div class="modal-foot"><button type="button" class="secondary" data-close>Cancel</button>' +
      '<button class="primary">Reset password</button></div></form></section></div>';
    document.getElementById('reset-password-form').dataset.userId = id;
  }
  else if (b.dataset.dispense) {
    confirmDispense(b.dataset.dispense);
  }
  else if (b.dataset.confirmDispense) {
    const button = b;
    button.disabled = true;
    api('prescriptions/' + b.dataset.confirmDispense + '/dispense',{method:'POST',body:'{}'})
      .then(async result => { await refresh(); render(); toast('Dispensed and added $' + result.bill_amount.toFixed(2) + ' to billing.'); })
      .catch(err => { const error = document.getElementById('dispense-error'); if (error) error.textContent = err.message; button.disabled = false; });
  }
  else if (b.dataset.aiPrompt) { aiDraft = b.dataset.aiPrompt; navigate('assistant'); }
  else if (b.dataset.calDay) { calendarDay = b.dataset.calDay; render(); }
  else if (b.dataset.month) {
    calendarMonth = new Date(calendarMonth.getFullYear(),calendarMonth.getMonth()+Number(b.dataset.month),1);
    calendarDay = localDate(calendarMonth); render();
  }
  else if (b.dataset.calEdit) { navigate('appointments'); openForm(Number(b.dataset.calEdit)); }
  else if (b.dataset.payBill) { const bill = Number(b.dataset.payBill); navigate('payments'); openForm(null,{bill_id:bill}); }
  else if (b.hasAttribute('data-explain-slots')) {
    const button = b; button.disabled = true;
    api('assistant/slots',{method:'POST',body:JSON.stringify({doctor_id:slotResults.doctor_id,date:slotResults.date})})
      .then(r => { const el = document.getElementById('slot-explanation'); if (el) el.textContent = r.answer; })
      .catch(err => { const el = document.getElementById('slot-explanation'); if (el) el.textContent = err.message; })
      .finally(() => { button.disabled = false; });
  }
  else if (b.dataset.example !== undefined) {
    const input = document.getElementById('ai-question'); aiDraft = aiExamples[Number(b.dataset.example)]; input.value = aiDraft; input.focus();
  }
  else if (b.hasAttribute('data-add')) openForm();
  else if (b.dataset.edit) openForm(Number(b.dataset.edit));
  else if (b.dataset.delete) confirmDelete(Number(b.dataset.delete));
  else if (b.hasAttribute('data-close')) closeModal();
});
document.addEventListener('submit',async e => {
  if (e.target.id === 'login-form') {
    e.preventDefault();
    const submit = e.target.querySelector('[type=submit]'); submit.disabled = true;
    try {
      const data = Object.fromEntries(new FormData(e.target));
      const result = await api('auth/login',{method:'POST',body:JSON.stringify(data)});
      currentUser = result.user;
      document.body.classList.remove('auth-required');
      updateUserHeader();
      await refresh();
      page = 'overview'; render();
    } catch (err) {
      currentUser = null;
      document.body.classList.add('auth-required');
      const error = document.getElementById('login-error');
      if (error) error.textContent = err.message;
      submit.disabled = false;
    }
    return;
  }
  if (e.target.id === 'user-form') {
    e.preventDefault();
    const submit = e.target.querySelector('[type=submit]'); submit.disabled = true;
    try {
      await api('users',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});
      document.getElementById('modal-root').innerHTML = '';
      userRecords = await api('users'); render(); toast('Staff account created.');
    } catch (err) {
      const error = document.getElementById('user-error');
      if (error) error.textContent = err.message;
      submit.disabled = false;
    }
    return;
  }
  if (e.target.id === 'reset-password-form') {
    e.preventDefault();
    const form = e.target, submit = form.querySelector('button.primary');
    submit.disabled = true;
    try {
      await api('users/' + form.dataset.userId,{method:'PUT',body:JSON.stringify(Object.fromEntries(new FormData(form)))});
      document.getElementById('modal-root').innerHTML = '';
      userRecords = await api('users'); render(); toast('Password reset. The staff member must sign in again.');
    } catch (err) {
      document.getElementById('reset-error').textContent = err.message;
      submit.disabled = false;
    }
    return;
  }
  if (e.target.id === 'change-password-form') {
    e.preventDefault();
    const form = e.target, submit = form.querySelector('button.primary');
    const values = Object.fromEntries(new FormData(form));
    const error = document.getElementById('change-password-error');
    if (values.new_password !== values.confirm_password) {
      error.textContent = 'The new passwords do not match.';
      return;
    }
    submit.disabled = true;
    try {
      await api('auth/password',{method:'POST',body:JSON.stringify(values)});
      document.getElementById('modal-root').innerHTML = '';
      toast('Password changed. Other sign-in sessions were ended.');
    } catch (err) {
      error.textContent = err.message;
      submit.disabled = false;
    }
    return;
  }
  if (e.target.id === 'edit-user-form') {
    e.preventDefault();
    const form = e.target, submit = form.querySelector('button.primary');
    submit.disabled = true;
    try {
      const updated = await api('users/' + form.dataset.userId,{method:'PUT',body:JSON.stringify(Object.fromEntries(new FormData(form)))});
      document.getElementById('modal-root').innerHTML = '';
      if (updated.id === currentUser.id) {
        currentUser = {id:updated.id,username:updated.username,full_name:updated.full_name,role:updated.role};
        updateUserHeader();
        await refresh();
      }
      userRecords = currentUser.role === 'admin' ? await api('users') : [];
      if ((page === 'users' && currentUser.role !== 'admin') || (page !== 'users' && !canPage(page))) page = 'overview';
      render(); toast('Staff account updated.');
    } catch (err) {
      const error = document.getElementById('edit-user-error');
      if (error) error.textContent = err.message;
      submit.disabled = false;
    }
    return;
  }
  if (e.target.id !== 'slots-form') return;
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  try {
    const result = await api('scheduling/slots?doctor_id=' + encodeURIComponent(data.doctor_id) + '&date=' + encodeURIComponent(data.date));
    slotResults = {...result,...data}; if (page === 'scheduling') render();
  } catch (err) { toast(err.message); }
});
document.addEventListener('input',e => {
  if (e.target.id === 'search') { query = e.target.value; document.getElementById('list-table').innerHTML = listTable(); }
  if (e.target.id === 'ai-question') aiDraft = e.target.value;
});
document.addEventListener('change',e => {
  if (e.target.id === 'ai-language') aiLanguage = e.target.value;
  if (e.target.id === 'filter') { filter = e.target.value; document.getElementById('list-table').innerHTML = listTable(); }
  if (e.target.id === 'date-filter') { dateFilter = e.target.value; document.getElementById('list-table').innerHTML = listTable(); }
});
document.addEventListener('keydown',e => { if (e.key === 'Escape') { closeModal(); document.getElementById('sidebar').classList.remove('open'); } });
document.getElementById('menu-button').innerHTML = icon('menu');
document.getElementById('menu-button').onclick = () => document.getElementById('sidebar').classList.toggle('open');
document.getElementById('workspace-icon').innerHTML = icon('hospital');
document.getElementById('header-date').textContent = new Date().toLocaleDateString(undefined,{weekday:'short',month:'short',day:'numeric',year:'numeric'});
try {
  if (localStorage.getItem('medflow-theme') === 'dark') document.documentElement.classList.add('dark');
  document.getElementById('theme-toggle').onclick = () => {
    const dark = document.documentElement.classList.toggle('dark');
    localStorage.setItem('medflow-theme',dark ? 'dark' : 'light');
  };
} catch (_) { /* Theme preference is optional. */ }
startApp().catch(err => showLogin(false,err.message));
