// Render each screen in a lightweight DOM stub. No browser packages required.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id,{
    innerHTML:'', textContent:'', value:'', onclick:null,
    classList:{add(){},remove(){},toggle(){return false;}},
    addEventListener(){}, querySelector(){return {focus(){}};}, focus(){}
  });
  return elements.get(id);
}
const document = {getElementById:element,addEventListener(){},documentElement:element('html'),body:element('body')};
const fetch = async url => {
  let data = [];
  if (url.includes('/auth/status')) data = {configured:true};
  if (url.includes('/auth/me')) data = {user:{id:1,username:'admin',full_name:'Admin User',role:'admin'}};
  if (url.includes('/reports/summary')) data = {appointments:[],billing:[],rooms:[],low_stock:[]};
  if (url.includes('/analytics')) data = {revenue:[],departments:[],balances:[]};
  if (url.includes('/insights')) data = {demand:[],inventory:[]};
  if (url.includes('/notifications')) data = {upcoming:[],low_stock:[]};
  if (url.includes('/audit')) data = [];
  if (url.includes('/assistant/status')) data = {configured:false};
  return {ok:true,json:async () => data};
};
const context = vm.createContext({document,fetch,window:{scrollTo(){}},localStorage:{getItem(){return null;},setItem(){}},
  setTimeout,clearTimeout,console,Date,Intl,FormData,encodeURIComponent});
for (const file of ['static/extended.js','static/app.js']) vm.runInContext(fs.readFileSync(file,'utf8'),context,{filename:file});
const tick = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  await tick();
  assert.match(element('main').innerHTML,/Welcome, Admin/);
  const pages = vm.runInContext('Object.keys(labels)',context);
  for (const page of pages) {
    vm.runInContext('navigate(' + JSON.stringify(page) + ')',context);
    await tick();
    assert.ok(element('main').innerHTML.length > 0,'Empty screen: ' + page);
    if (vm.runInContext('resources.includes(page)',context)) {
      vm.runInContext('openForm()',context);
      assert.match(element('modal-root').innerHTML,/Save record/,'Missing form: ' + page);
    }
  }
  console.log('Rendered ' + pages.length + ' screens and all record forms.');
})().catch(error => { console.error(error); process.exitCode = 1; });
