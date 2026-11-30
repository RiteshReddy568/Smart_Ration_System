const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
let state = { bookings: [], stock: [], shop: {}, telegramConnected: false };
const colors = ['#eaf2e8','#f3e9e2','#e9edf5','#f4ecde','#e8f1ef','#f2eaf4'];
const initials = name => name.split(/\s+/).slice(0,2).map(part=>part[0]||'').join('').toUpperCase();
const statusClass = status => `status-${status.toLowerCase()}`;
function statusBadge(status){return `<span class="status ${statusClass(status)}">${status}</span>`}
function filteredBookings(inputId, filterId){
  const q = ($(inputId)?.value||'').toLowerCase(), f = $(filterId)?.value||'All statuses';
  return state.bookings.filter(b => (!q || `${b.name} ${b.token} ${b.id}`.toLowerCase().includes(q)) && (f==='All statuses'||b.status===f));
}
function renderPeopleRows(items, compact=false){return items.map((b,i)=>`<tr><td><div class="person-cell"><span class="table-avatar" style="background:${colors[i%colors.length]}">${initials(b.name)}</span><span><b>${escapeHtml(b.name)}</b><small>${escapeHtml(b.phone||'')}</small></span></div></td><td><span class="token-pill">${escapeHtml(b.token)}</span>${compact?'':`<small class="ref-sub"> · ${escapeHtml(b.id)}</small>`}</td><td>${escapeHtml(b.slot)}</td>${compact?'':`<td><span class="channel-cell">${b.channel==='Telegram'?'➤':'⌂'} &nbsp;${escapeHtml(b.channel)}</span></td>`}<td>${statusBadge(b.status)}</td>${compact?'<td><button class="row-action" aria-label="More">···</button></td>':`<td>${b.status==='Completed'||b.status==='Cancelled'?'<span class="muted">—</span>':`<select class="action-select" data-status-id="${escapeHtml(b.id)}"><option value="">Update</option>${['Booked','Arrived','Serving','Completed','Missed','Cancelled'].filter(s=>s!==b.status).map(s=>`<option>${s}</option>`).join('')}</select>`}</td>`}</tr>`).join('')}
function escapeHtml(value=''){return String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function renderDashboard(){
  const active=state.bookings.filter(b=>!['Completed','Missed','Cancelled'].includes(b.status));
  const waiting=active.filter(b=>b.status!=='Serving');
  const complete=state.bookings.filter(b=>b.status==='Completed');
  const telegram=state.bookings.filter(b=>b.channel==='Telegram').length, assisted=state.bookings.filter(b=>b.channel!=='Telegram').length;
  $('#stat-total').textContent=state.bookings.length;$('#stat-waiting').textContent=waiting.length;$('#stat-completed').textContent=complete.length;
  $('#waiting-inline').textContent=`${waiting.length} ${waiting.length===1?'beneficiary':'beneficiaries'}`;$('#queue-nav-count').textContent=active.length;
  $('#channel-total').textContent=state.bookings.length;$('#telegram-count').innerHTML=`${telegram} <small>(${state.bookings.length?Math.round(telegram/state.bookings.length*100):0}%)</small>`;$('#assisted-count').innerHTML=`${assisted} <small>(${state.bookings.length?Math.round(assisted/state.bookings.length*100):0}%)</small>`;
  const serving=state.bookings.find(b=>b.status==='Serving');const next=waiting.find(b=>b.status==='Arrived')||waiting.find(b=>b.status==='Booked');
  $('#serving-token').textContent=serving?.token||'—';$('#serving-name').innerHTML=serving?`${escapeHtml(serving.name)} <span class="tag ${serving.channel==='Telegram'?'':'assisted-tag'}">${escapeHtml(serving.channel)}</span>`:'No token is being served';
  $('#next-name').textContent=next?.name||'Queue is clear';$('#next-token').textContent=next?.token||'—';
  $('#queue-preview').innerHTML=state.bookings.slice(0,4).map((b,i)=>`<tr><td><div class="person-cell"><span class="table-avatar" style="background:${colors[i%colors.length]}">${initials(b.name)}</span><span><b>${escapeHtml(b.name)}</b><small>${escapeHtml(b.phone||'')}</small></span></div></td><td><span class="token-pill">${escapeHtml(b.token)}</span></td><td>${escapeHtml(b.slot)}</td><td>${statusBadge(b.status)}</td><td><button class="row-action" aria-label="More">···</button></td></tr>`).join('')||'<tr><td colspan="5">No bookings yet.</td></tr>';
  $('#stock-snapshot').innerHTML=state.stock.map(s=>`<div class="stock-row"><span class="stock-product-icon">◈</span><span class="stock-item"><b>${escapeHtml(s.name)}</b><small>${escapeHtml(s.quantity)}</small></span><span class="stock-status ${s.status==='Low stock'?'low':''}">${escapeHtml(s.status)}</span></div>`).join('');
  $('#stat-total').textContent=state.bookings.length;$('#channel-total').textContent=state.bookings.length;
  $('#telegram-indicator').classList.toggle('connected',state.telegramConfigured);$('#telegram-state').textContent=state.telegramConfigured?'Token configured':'Setup needed';$('#telegram-description').textContent=state.telegramConfigured?'Register the webhook to receive beneficiary messages.':'Add TELEGRAM_BOT_TOKEN in Vercel environment variables.';
  $('#logout-button').classList.toggle('hidden',Boolean(state.localPreview));$('#register-webhook').classList.toggle('hidden',Boolean(state.localPreview));
  renderQueue();renderBookings();renderStock();renderReports();
}
function renderQueue(){
  const active=state.bookings.filter(b=>!['Completed','Missed','Cancelled'].includes(b.status));
  const values=[['In queue',active.filter(b=>b.status!=='Serving').length,'Awaiting or checked in'],['Arrived',state.bookings.filter(b=>b.status==='Arrived').length,'Ready for service'],['Serving',state.bookings.filter(b=>b.status==='Serving').length,'Currently at counter'],['Completed',state.bookings.filter(b=>b.status==='Completed').length,'Distribution recorded']];
  $('#queue-summary').innerHTML=values.map(([label,n,caption])=>`<article class="summary-card"><span>${label}</span><b>${n}</b><small>${caption}</small></article>`).join('');
  $('#queue-table').innerHTML=renderPeopleRows(filteredBookings('#queue-search','#queue-filter'))||'<tr><td colspan="6">No matching beneficiaries.</td></tr>';
}
function renderBookings(){
  const vals=[['All bookings',state.bookings.length],['Telegram',state.bookings.filter(b=>b.channel==='Telegram').length],['Assisted',state.bookings.filter(b=>b.channel!=='Telegram').length],['Completed',state.bookings.filter(b=>b.status==='Completed').length]];
  $('#booking-kpis').innerHTML=vals.map(([label,n])=>`<article class="booking-kpi"><span>${label}</span><b>${n}</b></article>`).join('');
  $('#booking-table').innerHTML=renderPeopleRows(filteredBookings('#booking-search','#booking-filter'))||'<tr><td colspan="6">No matching bookings.</td></tr>';
}
function renderStock(){
  const icon={Rice:'◌',Wheat:'❋',Sugar:'◇'};
  $('#inventory-grid').innerHTML=state.stock.map(item=>`<article class="panel inventory-card"><div class="inventory-head"><span class="stock-product-icon">${icon[item.name]||'◈'}</span><span><b>${escapeHtml(item.name)}</b><small>Monthly distribution item</small></span></div><div class="inventory-fields"><label>Quantity available<input data-stock-quantity="${escapeHtml(item.name)}" value="${escapeHtml(item.quantity)}"></label><label>Availability<select data-stock-status="${escapeHtml(item.name)}"><option ${item.status==='Available'?'selected':''}>Available</option><option ${item.status==='Low stock'?'selected':''}>Low stock</option><option ${item.status==='Out of stock'?'selected':''}>Out of stock</option></select></label></div><div class="inventory-state"><span>Beneficiary visibility</span><b class="stock-status ${item.status==='Low stock'?'low':''}">${escapeHtml(item.status)}</b></div></article>`).join('');
}
function renderReports(){
  const total=state.bookings.length,completed=state.bookings.filter(b=>b.status==='Completed').length,missed=state.bookings.filter(b=>b.status==='Missed').length,assisted=state.bookings.filter(b=>b.channel!=='Telegram').length;
  $('#report-bookings').textContent=total;$('#report-completed').textContent=completed;$('#report-missed').textContent=missed;$('#report-assisted').textContent=assisted;
  const statuses=['Booked','Arrived','Serving','Completed','Missed'];const counts=statuses.map(s=>state.bookings.filter(b=>b.status===s).length);const max=Math.max(1,...counts);
  $('#report-chart').innerHTML=statuses.map((s,i)=>`<div class="chart-col"><div class="chart-bars"><i style="height:${Math.max(9,counts[i]/max*150)}px" title="${counts[i]} ${s}"></i><i style="height:${Math.max(7,Math.round(counts[i]/max*120))}px" title="Previous period (sample)"></i></div><small>${s}</small></div>`).join('');
}
async function reload(){try{const res=await fetch('/api/state',{cache:'no-store'});if(res.status===401){location.replace('/login');return}if(!res.ok){const error=await res.json().catch(()=>({}));throw Error(error.error||'Could not load shop data.')}state=await res.json();renderDashboard()}catch(error){showToast(error.message||'Could not load shop data.')}}
let toastTimer;
function showToast(message){const t=$('#toast');t.textContent=message;t.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove('show'),2600)}
function showPage(page){$$('.page-section').forEach(s=>s.classList.add('hidden'));const section=$(`#page-${page}`);if(section)section.classList.remove('hidden');$$('.nav-link').forEach(a=>a.classList.toggle('active',a.dataset.page===page));$('#crumb-page').textContent=({overview:'Overview',queue:'Daily queue',bookings:'Bookings',stock:'Stock',feedback:'Feedback',reports:'Reports',settings:'Settings'})[page]||'Overview';history.replaceState(null,'',`#${page}`);$('#sidebar').classList.remove('open');window.scrollTo({top:0,behavior:'smooth'})}
function openModal(){$('#modal-backdrop').classList.remove('hidden');setTimeout(()=>$('#booking-form [name="name"]').focus(),20)}function closeModal(){$('#modal-backdrop').classList.add('hidden');$('#booking-form').reset()}
async function updateBooking(id,status){const res=await fetch(`/api/bookings/${encodeURIComponent(id)}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status})});if(res.status===401){location.replace('/login');return}const result=await res.json();if(!res.ok){showToast(result.error||'Update failed');return}await reload();showToast(`Booking updated to ${status.toLowerCase()}.`)}
async function callNext(){const serving=state.bookings.find(b=>b.status==='Serving');if(serving){await updateBooking(serving.id,'Completed')}const next=state.bookings.find(b=>b.status==='Arrived')||state.bookings.find(b=>b.status==='Booked');if(next){await updateBooking(next.id,'Serving');showToast(`Now serving ${next.token}.`)}else showToast('No one is waiting in the queue.')}
async function saveStock(){const payload={};$$('[data-stock-quantity]').forEach(input=>{const key=input.dataset.stockQuantity;payload[key]={quantity:input.value.trim()||'Not updated',status:$(`[data-stock-status="${CSS.escape(key)}"]`).value}});const res=await fetch('/api/stock',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});if(res.status===401){location.replace('/login');return}if(res.ok){await reload();showToast('Stock information updated.')}else showToast('Could not update stock information.')}
async function registerWebhook(){const button=$('#register-webhook');button.disabled=true;button.textContent='Registering…';try{const res=await fetch('/api/webhook',{method:'POST'});const result=await res.json();if(!res.ok)throw Error(result.error||'Could not register webhook.');showToast('Telegram webhook registered. Message your bot with /start.');}catch(error){showToast(error.message)}finally{button.disabled=false;button.innerHTML='Register Telegram webhook <span>→</span>'}}
function exportCsv(){const rows=[['Booking reference','Token','Beneficiary','Phone','Slot','Status','Channel'],...state.bookings.map(b=>[b.id,b.token,b.name,b.phone,b.slot,b.status,b.channel])];const csv=rows.map(row=>row.map(v=>`"${String(v).replaceAll('"','""')}"`).join(',')).join('\r\n');const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));link.download='smartration-bookings.csv';link.click();URL.revokeObjectURL(link.href);showToast('CSV report exported.')}
async function createBooking(event){event.preventDefault();const form=new FormData(event.currentTarget);const res=await fetch('/api/bookings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(form.entries()))});if(res.status===401){location.replace('/login');return}const result=await res.json();if(!res.ok){showToast(result.error||'Could not create booking.');return}closeModal();await reload();showToast(`Booking confirmed. Token ${result.booking.token}.`)}
document.addEventListener('click',event=>{
 const nav=event.target.closest('[data-page]');if(nav){event.preventDefault();showPage(nav.dataset.page);return}
 const go=event.target.closest('[data-goto]');if(go){showPage(go.dataset.goto);return}
 if(event.target.closest('#add-booking-button,[data-new-booking]'))openModal();
 if(event.target.closest('#modal-close,#cancel-modal'))closeModal();
 if(event.target.id==='modal-backdrop')closeModal();
 if(event.target.closest('#call-next,#call-next-full'))callNext();
 if(event.target.closest('#update-stock,#stock-save-top'))saveStock();
 if(event.target.closest('#export-button,#export-report'))exportCsv();
 if(event.target.closest('.banner-close'))event.target.closest('.notice-banner').remove();
 if(event.target.closest('#mobile-menu'))$('#sidebar').classList.toggle('open');
 if(event.target.closest('#bell-button'))showToast('You’re all caught up on shop notifications.');
 if(event.target.closest('#save-shop'))showToast('Shop details saved for this prototype.');
 if(event.target.closest('#logout-button')){fetch('/api/auth',{method:'DELETE'}).finally(()=>location.replace('/login'));}
 if(event.target.closest('#register-webhook'))registerWebhook();
 if(event.target.closest('#sample-feedback'))showToast('Sample feedback will be available once feedback intake is connected.');
 if(event.target.closest('#date-select'))showToast('Showing today’s distribution schedule.');
});
document.addEventListener('change',event=>{if(event.target.matches('[data-status-id]')&&event.target.value)updateBooking(event.target.dataset.statusId,event.target.value);if(event.target.matches('[data-stock-status]'))event.target.closest('.inventory-card').querySelector('.inventory-state b').textContent=event.target.value});
$('#booking-form').addEventListener('submit',createBooking);
$('#queue-search').addEventListener('input',renderQueue);$('#queue-filter').addEventListener('change',renderQueue);$('#booking-search').addEventListener('input',renderBookings);$('#booking-filter').addEventListener('change',renderBookings);
const d=new Date();$('#date-full').textContent=d.toLocaleDateString('en-IN',{day:'numeric',month:'long',year:'numeric'});$('#today-label').textContent=d.toLocaleDateString('en-IN',{weekday:'long'}).toUpperCase();
const route=location.hash.replace('#','');showPage(['overview','queue','bookings','stock','feedback','reports','settings'].includes(route)?route:'overview');reload();
