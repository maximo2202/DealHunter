let state = {
  tab: 'dashboard',
  online: false,
  stores: [],
  searches: [],
  matches: [],
  stats: null,
  logs: [],
  template: '',
  apiKey: localStorage.getItem('dh_api_key') || '',
  selectedConfig: '',
};

function toast(msg, type='info') {
  const c = document.querySelector('.toast-container') || (() => { const d=document.createElement('div'); d.className='toast-container'; document.body.appendChild(d); return d; })();
  const t = document.createElement('div');
  t.className = `alert alert-${type} shadow-sm`;
  t.textContent = msg;
  c.appendChild(t);
  setTimeout(() => t.remove(), 3000);
}

function setOnline(v) {
  state.online = v;
  const b = document.getElementById('apiStatus');
  b.textContent = v ? 'API: online' : 'API: offline';
  b.className = 'badge ' + (v ? 'bg-success' : 'bg-danger offline-badge');
}

async function refreshOnline() {
  const v = await API.isOnline();
  setOnline(v);
  if (v) {
    const n = await API.syncQueue();
    if (n) toast(`Sincronizados ${n} cambios pendientes`, 'success');
  }
}

function esc(s){ return (s==null?'':String(s)).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function sig(arr){ if (!Array.isArray(arr)) return ''; return arr.length + ':' + (arr[0]?.id ?? arr[0]?.store_id ?? '') + ':' + (arr[arr.length-1]?.id ?? arr[arr.length-1]?.store_id ?? ''); }

function money(cents){ return '$' + (cents/100).toFixed(2); }

// ---------- Dashboard ----------
function drawDashboard() {
  const s = state.stats || {};
  document.getElementById('content').innerHTML = `
    <div class="row g-3">
      <div class="col-md-3"><div class="card"><div class="card-body"><h6>Tiendas</h6><h2>${state.stores.length}</h2></div></div></div>
      <div class="col-md-3"><div class="card"><div class="card-body"><h6>Búsquedas</h6><h2>${state.searches.length}</h2></div></div></div>
      <div class="col-md-3"><div class="card"><div class="card-body"><h6>Matches</h6><h2>${state.matches.length}</h2></div></div></div>
      <div class="col-md-3"><div class="card"><div class="card-body"><h6>Runs</h6><h2>${s.total_runs||0}</h2></div></div></div>
    </div>
    <div class="row g-3 mt-2">
      <div class="col-md-12"><div class="card"><div class="card-body"><h6>Test actualización frontend</h6><p class="mb-0">maximo decimo meridio</p></div></div></div>
    </div>
    <div class="mt-3">
      <button class="btn btn-primary" onclick="quickRun()">Run now (todas)</button>
      <button class="btn btn-secondary ms-2" onclick="location.hash='#matches'">Ver resultados</button>
    </div>
  `;
}
async function renderDashboard() {
  // Instant from cache
  if (!state.stats) { try { const c = await DB.getSetting('stats'); if (c) state.stats = c; } catch(e){} }
  if (!state.matches.length) { try { const c = await DB.getAll('matches'); if (c && c.length) state.matches = c; } catch(e){} }
  drawDashboard();
  // Background refresh
  API.getStats().then(s => { state.stats = s; DB.setSetting('stats', s).catch(()=>{}); drawDashboard(); }).catch(()=>{});
  API.listMatches().then(d => { if (sig(d) !== sig(state.matches)) { state.matches = d; DB.clear('matches').then(()=>{ for(const m of d) DB.put('matches', {...m, id: m.id}); }).catch(()=>{}); drawDashboard(); } }).catch(()=>{});
}

async function quickRun() {
  if (!state.online) { toast('API offline: no se puede ejecutar', 'warning'); return; }
  try {
    const r = await API.runNow(null);
    if (r.skipped && r.skipped.length && (!r.started || !r.started.length)) { toast('Ya hay un run en curso', 'warning'); return; }
    toast('Run iniciado (todas)', 'success');
    startRunPolling();
  } catch(e){ toast('Error: '+e.message, 'danger'); }
}

// ---------- Stores ----------
function drawStores() {
  const rows = (state.stores || []).map(s => `
    <tr>
      <td>${esc(s.name)}</td>
      <td>${esc(s.type)}</td>
      <td>${esc(s.domain)}</td>
      <td>${s.active?'<span class="badge bg-success">activa</span>':'<span class="badge bg-secondary">inactiva</span>'}${s._pending?' <span class="badge bg-warning">pendiente</span>':''}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editStore('${esc(s.id||s.store_id)}')">Editar</button>
        <button class="btn btn-sm btn-outline-danger" onclick="removeStore('${esc(s.id||s.store_id)}')">Borrar</button>
        <button class="btn btn-sm btn-outline-secondary" onclick="testStore('${esc(s.id||s.store_id)}')">Test</button>
      </td>
    </tr>`).join('');
  document.getElementById('content').innerHTML = `
    <div class="d-flex justify-content-between mb-2">
      <h4>Tiendas</h4>
      <button class="btn btn-success" onclick="showStoreForm()">+ Nueva tienda</button>
    </div>
    <div id="storeForm" class="card mb-3 d-none">
      <div class="card-body">
        <div class="form-grid">
          <input id="sf_name" class="form-control" placeholder="Nombre">
          <select id="sf_type" class="form-select">
            <option value="tiendanube">TiendaNube</option>
            <option value="shopify">Shopify</option>
            <option value="woocommerce">WooCommerce</option>
            <option value="generic_jsonld">Generic JSON-LD</option>
            <option value="playwright">Playwright (JS/anti-bot)</option>
          </select>
          <input id="sf_domain" class="form-control" placeholder="dominio (ej. ticaclub.com.ar)">
          <input id="sf_baseurl" class="form-control" placeholder="base_url (opcional)">
          <input id="sf_rate" class="form-control" type="number" step="0.5" value="2" placeholder="rate_limit">
        </div>
        <div class="mt-2">
          <button class="btn btn-primary" onclick="saveStore()">Guardar</button>
          <button class="btn btn-secondary ms-2" onclick="hideStoreForm()">Cancelar</button>
        </div>
      </div>
    </div>
    <table class="table table-sm table-striped">
      <thead><tr><th>Nombre</th><th>Tipo</th><th>Dominio</th><th>Estado</th><th>Acciones</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="5" class="empty">Sin tiendas</td></tr>'}</tbody>
    </table>
  `;
}

async function renderStores() {
  if (!state.stores || !state.stores.length) {
    try { state.stores = await API.listStores(); } catch (e) { state.stores = state.stores || []; }
    drawStores();
    return;
  }
  drawStores();
  if (!state._storesRefreshing) {
    state._storesRefreshing = true;
    API.listStores().then(d => {
      if (sig(d) !== sig(state.stores)) {
        state.stores = d;
        drawStores();
      }
    }).catch(() => {}).finally(() => { state._storesRefreshing = false; });
  }
}

let editingStoreId = null;
function showStoreForm(data=null) {
  editingStoreId = data ? (data.id||data.store_id) : null;
  document.getElementById('storeForm').classList.remove('d-none');
  if (data) {
    document.getElementById('sf_name').value = data.name||'';
    document.getElementById('sf_type').value = data.type||'tiendanube';
    document.getElementById('sf_domain').value = data.domain||'';
    document.getElementById('sf_baseurl').value = data.base_url||'';
    document.getElementById('sf_rate').value = data.rate_limit||2;
  } else {
    document.getElementById('sf_name').value = '';
    document.getElementById('sf_type').value = 'tiendanube';
    document.getElementById('sf_domain').value = '';
    document.getElementById('sf_baseurl').value = '';
    document.getElementById('sf_rate').value = 2;
  }
}
function hideStoreForm() { document.getElementById('storeForm').classList.add('d-none'); editingStoreId=null; }

async function saveStore() {
  const payload = {
    name: document.getElementById('sf_name').value.trim(),
    type: document.getElementById('sf_type').value,
    domain: document.getElementById('sf_domain').value.trim(),
    base_url: document.getElementById('sf_baseurl').value.trim() || ('https://' + document.getElementById('sf_domain').value.trim()),
    rate_limit: parseFloat(document.getElementById('sf_rate').value) || 2,
    active: true,
  };
  if (!payload.name || !payload.domain) { toast('Nombre y dominio requeridos', 'warning'); return; }
  try {
    let r;
    if (editingStoreId) r = await API.updateStore(editingStoreId, payload);
    else r = await API.createStore(payload);
    // update local state without refetch
    const idx = state.stores.findIndex(x => (x.id||x.store_id) === (editingStoreId || (r && (r.id||r.store_id))));
    const obj = { ...(r||payload), id: r ? (r.id||r.store_id) : (payload.id||editingStoreId) };
    if (idx >= 0) state.stores[idx] = obj; else state.stores.push(obj);
    toast('Guardado', 'success');
    hideStoreForm();
    drawStores();
  } catch(e){ toast('Error: '+e.message, 'danger'); }
}

async function editStore(id) {
  const s = state.stores.find(x => (x.id||x.store_id)===id);
  showStoreForm(s);
}

async function removeStore(id) {
  if (!confirm('¿Borrar tienda?')) return;
  await API.deleteStore(id);
  toast('Borrada', 'success');
  await renderStores();
}

async function testStore(id) {
  const r = await API.testStore(id);
  toast(r.ok ? `OK (${r.status_code})` : `Fallo: ${r.error||r.status_code}`, r.ok?'success':'danger');
}

// ---------- Searches ----------
function drawSearches() {
  const rows = (state.searches || []).map(s => `
    <tr>
      <td>${esc(s.name||s.id)}</td>
      <td>${esc(s.query)}</td>
      <td>${(s.sizes||[]).join(', ')||'-'}</td>
      <td>${money(s.max_price)}</td>
      <td>${esc(s.schedule_cron||s.schedule)}</td>
      <td>${s.active?'<span class="badge bg-success">activa</span>':'<span class="badge bg-secondary">pausada</span>'}${s._pending?' <span class="badge bg-warning">pendiente</span>':''}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editSearch('${esc(s.id||s.rule_id)}')">Editar</button>
        <button class="btn btn-sm btn-outline-danger" onclick="removeSearch('${esc(s.id||s.rule_id)}')">Borrar</button>
        <button class="btn btn-sm btn-outline-warning" onclick="toggleSearch('${esc(s.id||s.rule_id)}')">${s.active?'Pausar':'Activar'}</button>
        <button class="btn btn-sm btn-outline-info" onclick="runSearch('${esc(s.id||s.rule_id)}')">Run</button>
      </td>
    </tr>`).join('');
  document.getElementById('content').innerHTML = `
    <div class="d-flex justify-content-between mb-2">
      <h4>Búsquedas</h4>
      <button class="btn btn-success" onclick="showSearchForm()">+ Nueva búsqueda</button>
    </div>
    <div id="searchForm" class="card mb-3 d-none">
      <div class="card-body">
         <div class="form-grid">
           <input id="qf_name" class="form-control" placeholder="Nombre">
           <input id="qf_query" class="form-control" placeholder="Query (frases separadas por coma)">
            <input id="qf_maxprice" class="form-control" type="number" placeholder="Precio máximo (pesos, opcional)">
            <input id="qf_secondary" class="form-control" placeholder="Querys secundarias (coma, OR obligatorio)">
           <input id="qf_exclude" class="form-control" placeholder="Excluir (coma)">
           <input id="qf_schedule" class="form-control" placeholder="Cron (ej. 0 */2 * * *)">
           <input id="qf_timezone" class="form-control" placeholder="Timezone" value="America/Argentina/Buenos_Aires">
            <select id="qf_condition" class="form-select">
              <option value="ANY">Condición: cualquiera</option>
              <option value="NEW">Nueva</option>
              <option value="USED">Usada</option>
            </select>
            <div class="d-flex gap-2 align-items-start">
              <select id="qf_size_type" class="form-select" style="max-width:150px" onchange="onSizeTypeChange()">
                <option value="letters">Talle: Letras</option>
                <option value="numbers">Talle: Números</option>
              </select>
              <details class="d-inline-block position-relative" id="sizeDetails">
                <summary class="btn btn-outline-secondary" style="cursor:pointer; list-style:none;">Talles</summary>
                <div id="sizeDropdownMenu" class="border rounded bg-white shadow-sm p-2" style="position:absolute; z-index:1050; max-height:220px; overflow:auto; min-width:130px; top:100%; left:0; margin-top:4px;">
                </div>
              </details>
            </div>
          </div>
        <div class="mt-2">
          <button class="btn btn-primary" onclick="saveSearch()">Guardar</button>
          <button class="btn btn-secondary ms-2" onclick="hideSearchForm()">Cancelar</button>
        </div>
      </div>
    </div>
    <table class="table table-sm table-striped">
      <thead><tr><th>Nombre</th><th>Query</th><th>Talles</th><th>Max price</th><th>Schedule</th><th>Estado</th><th>Acciones</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="7" class="empty">Sin búsquedas</td></tr>'}</tbody>
    </table>
  `;
}

let editingSearchId = null;
function showSearchForm(data=null) {
  editingSearchId = data ? (data.id||data.rule_id) : null;
  document.getElementById('searchForm').classList.remove('d-none');
  if (data) {
    document.getElementById('qf_name').value = data.name||'';
    document.getElementById('qf_query').value = data.query||'';
    document.getElementById('qf_maxprice').value = data.max_price ? Math.round(data.max_price/100) : '';
    document.getElementById('qf_secondary').value = (data.synonyms||[]).join(', ');
    document.getElementById('qf_exclude').value = (data.exclude||[]).join(', ');
    document.getElementById('qf_schedule').value = data.schedule_cron||data.schedule||'';
    document.getElementById('qf_timezone').value = data.timezone||'America/Argentina/Buenos_Aires';
    document.getElementById('qf_condition').value = data.condition||'ANY';
    const sizes = data.sizes || [];
    document.getElementById('qf_size_type').value = inferSizeType(sizes);
    populateSizeOptions(sizes);
  } else {
    document.getElementById('qf_size_type').value = 'letters';
    populateSizeOptions([]);
  }
}
function hideSearchForm() { document.getElementById('searchForm').classList.add('d-none'); editingSearchId=null; }

const SIZE_OPTIONS = {
  letters: ['S','M','L','XL','XXL','XXXL'],
  numbers: ['34','36','38','40','42','44','46','48'],
};
let selectedSizes = new Set();
function getSelectedSizes() { return Array.from(selectedSizes); }
function updateSizeButtonLabel() {
  const summary = document.querySelector('#sizeDetails summary');
  if (!summary) return;
  const n = selectedSizes.size;
  summary.textContent = n ? `Talles (${n})` : 'Talles';
}
function populateSizeOptions(selected = []) {
  selectedSizes = new Set(selected);
  const type = document.getElementById('qf_size_type').value;
  const menu = document.getElementById('sizeDropdownMenu');
  if (!menu) return;
  menu.innerHTML = SIZE_OPTIONS[type].map(v => `
    <li>
      <label class="dropdown-item d-flex align-items-center gap-2" style="cursor:pointer;">
        <input type="checkbox" class="form-check-input me-1" value="${v}" ${selectedSizes.has(v)?'checked':''} onchange="toggleSize('${v}', this.checked)">
        <span class="${selectedSizes.has(v)?'fw-bold text-primary':''}">${v}</span>
      </label>
    </li>`).join('');
  updateSizeButtonLabel();
}
function toggleSize(value, checked) {
  if (checked) selectedSizes.add(value); else selectedSizes.delete(value);
  // visual feedback: bold primary for selected
  const menu = document.getElementById('sizeDropdownMenu');
  if (menu) {
    menu.querySelectorAll('label').forEach(lbl => {
      const cb = lbl.querySelector('input');
      const span = lbl.querySelector('span');
      if (cb && span) {
        if (cb.checked) { span.classList.add('fw-bold','text-primary'); }
        else { span.classList.remove('fw-bold','text-primary'); }
      }
    });
  }
  updateSizeButtonLabel();
}
function onSizeTypeChange() {
  selectedSizes = new Set();
  populateSizeOptions([]);
}
function inferSizeType(sizes) {
  if (!sizes || !sizes.length) return 'letters';
  const first = String(sizes[0]);
  return /^\d+$/.test(first) ? 'numbers' : 'letters';
}

async function saveSearch() {
   const payload = {
    name: document.getElementById('qf_name').value.trim(),
    query: document.getElementById('qf_query').value.trim(),
    max_price: document.getElementById('qf_maxprice').value ? Math.round(parseFloat(document.getElementById('qf_maxprice').value) * 100) : null,
    synonyms: document.getElementById('qf_secondary').value.split(',').map(x=>x.trim()).filter(Boolean),
    exclude: document.getElementById('qf_exclude').value.split(',').map(x=>x.trim()).filter(Boolean),
    schedule_cron: document.getElementById('qf_schedule').value.trim() || '0 */2 * * *',
    timezone: document.getElementById('qf_timezone').value.trim() || 'America/Argentina/Buenos_Aires',
    condition: document.getElementById('qf_condition').value,
    sizes: (function(){ const v = getSelectedSizes(); return v.length ? v : null; })(),
    active: true,
    fuzzy: false,
  };
  // no required fields; generate name if missing
  if (!payload.name) payload.name = payload.query || (payload.synonyms && payload.synonyms[0]) || 'busqueda';
  try {
    let r;
    if (editingSearchId) r = await API.updateSearch(editingSearchId, payload);
    else r = await API.createSearch(payload);
    const idx = state.searches.findIndex(x => (x.id||x.rule_id) === (editingSearchId || (r && (r.id||r.rule_id))));
    const obj = { ...(r||payload), id: r ? (r.id||r.rule_id) : (payload.id||editingSearchId) };
    if (idx >= 0) state.searches[idx] = obj; else state.searches.push(obj);
    toast('Guardado', 'success');
    hideSearchForm();
    drawSearches();
  } catch(e){ toast('Error: '+e.message, 'danger'); }
}

async function editSearch(id) {
  const s = state.searches.find(x => (x.id||x.rule_id)===id);
  showSearchForm(s);
}
async function removeSearch(id) {
  if (!confirm('¿Borrar búsqueda?')) return;
  await API.deleteSearch(id);
  toast('Borrada', 'success');
  await renderSearches();
}
async function toggleSearch(id) {
  const s = state.searches.find(x => (x.id||x.rule_id)===id);
  if (!s) return;
  await API.updateSearch(id, { active: !s.active });
  await renderSearches();
}
async function runSearch(id) {
  if (!state.online) { toast('API offline', 'warning'); return; }
  try {
    const r = await API.runNow([id]);
    if (r.skipped && r.skipped.length && (!r.started || !r.started.length)) { toast('Ya hay un run en curso', 'warning'); return; }
    toast('Run iniciado', 'success');
    startRunPolling();
  } catch(e){ toast('Error: '+e.message, 'danger'); }
}

let _runPollTimer = null;
function startRunPolling() {
  if (_runPollTimer) return;
  const baselineLatest = (state.logs && state.logs.length) ? state.logs[0]?.triggered_at : null;
  _runPollTimer = setInterval(async () => {
    if (document.hidden) return;
    try {
      const runs = await API.listRuns();
      const arr = Array.isArray(runs) ? runs : (runs.runs || []);
      const latest = arr.length ? arr[0]?.triggered_at : null;
      if (latest && latest !== baselineLatest) {
        clearInterval(_runPollTimer); _runPollTimer = null;
        const cfg = state.selectedConfig || '';
        try {
          const d = await API.listMatches(cfg || null);
          if (state.selectedConfig === cfg) {
            state.matches = d;
            state._matchCfg = cfg;
          }
        } catch(e){}
        if (state.tab === 'matches') renderMatches();
        if (state.tab === 'dashboard') renderDashboard();
        toast('Run terminado, resultados actualizados', 'success');
      }
    } catch(e){}
  }, 5000);
  setTimeout(() => { if (_runPollTimer) { clearInterval(_runPollTimer); _runPollTimer = null; } }, 600000);
}

// ---------- Matches ----------
function drawMatches(cfg) {
  cfg = cfg || state.selectedConfig || '';
  const filterOpts = state.searches.map(s => `<option value="${esc(s.id||s.rule_id)}" ${cfg===(s.id||s.rule_id)?'selected':''}>${esc(s.name||s.id)}</option>`).join('');
  const cards = (state.matches || []).map(m => {
    const cfgName = (state.searches.find(s => (s.id||s.rule_id) === m.search_config_id) || {}).name || m.search_config_id || '';
    const img = m.image_url ? `<img src="${esc(m.image_url)}" alt="" loading="lazy" decoding="async">` : `<div class="bg-light d-flex align-items-center justify-content-center" style="height:180px">Sin foto</div>`;
    return `
    <div class="col-md-6 col-lg-4 mb-3">
      <div class="card h-100 position-relative">
        <button class="btn btn-sm text-danger position-absolute top-0 end-0 m-1 p-0" onclick="deleteOneMatch(${m.id})" title="Borrar resultado" style="z-index:2;line-height:1;">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M5.5 5.5A.5.5 0 0 1 6 6v6a.5.5 0 0 1-1 0V6a.5.5 0 0 1 .5-.5zm2.5.5a.5.5 0 0 0-1 0v6a.5.5 0 0 0 1 0V6zm2 .5a.5.5 0 0 1 .5-.5.5.5 0 0 1 .5.5v6a.5.5 0 0 1-1 0V6z"/><path fill-rule="evenodd" d="M14.5 3a1 1 0 0 1-1 1H13v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V4h-.5a1 1 0 0 1 0-2H5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1h2.5a1 1 0 0 1 1 1zM4.118 4 4 4.059V13a1 1 0 0 0 1 1h6a1 1 0 0 0 1-1V4.059L11.882 4H4.118zM2.5 3h11V2h-11v1z"/></svg>
        </button>
        <div class="row g-0 h-100">
          <div class="col-4 card-match">${img}</div>
          <div class="col-8">
            <div class="card-body p-2">
              <h6 class="card-title mb-1"><a href="${esc(m.product_url)}" target="_blank" class="match-link">${esc(m.title)}</a></h6>
              <p class="mb-1">${money(m.price_cents)} ${m.original_price_cents? `<small class="text-muted text-decoration-line-through">${money(m.original_price_cents)}</small>`:''}</p>
              <small class="text-muted">${esc(m.availability)} · ${esc(m.brand||'')}</small><br>
              <small class="text-primary">${esc(cfgName)}</small><br>
              <small class="text-muted">${new Date(m.matched_at).toLocaleString()}</small>
              <div class="mt-1"><a href="${esc(m.product_url)}" target="_blank" class="btn btn-sm btn-primary">Ir a tienda</a></div>
            </div>
          </div>
        </div>
      </div>
    </div>`;
  }).join('');
  document.getElementById('content').innerHTML = `
    <div class="d-flex justify-content-between align-items-center mb-2">
      <h4>Resultados</h4>
      <div class="d-flex gap-2">
        <button class="btn btn-sm btn-outline-danger" onclick="clearMatches()">Borrar todos</button>
        <select id="matchFilter" class="form-select w-auto" onchange="state.selectedConfig=this.value; renderMatches()">
        <option value="">Todas</option>${filterOpts}
      </select>
    </div>
    </div>
    <div class="row">${cards || '<div class="empty col-12">Sin resultados</div>'}</div>
    ${cards ? `<div class="text-center mt-2"><button class="btn btn-sm btn-outline-secondary" onclick="loadMoreMatches()">Cargar más</button></div>` : ''}
  `;
}

async function deleteOneMatch(id) {
  try {
    await API.deleteMatch(id);
    toast('Resultado borrado', 'success');
    await renderMatches();
  } catch (e) {
    toast('Error: ' + e.message, 'danger');
  }
}

async function loadMoreMatches() {
  const cfg = state.selectedConfig || '';
  const newLimit = (state.matches || []).length + (cfg ? 50 : 100);
  try {
    const d = await API.listMatches(cfg || null, newLimit);
    // merge by id
    const byId = new Map((state.matches || []).map(m => [m.id, m]));
    for (const m of d) byId.set(m.id, m);
    state.matches = Array.from(byId.values());
    state._matchCfg = cfg;
    drawMatches(cfg);
  } catch (e) { toast('Error: ' + e.message, 'danger'); }
}

async function renderSearches() {
  if (!state.searches || !state.searches.length) {
    try { state.searches = await API.listSearches(); } catch (e) { state.searches = state.searches || []; }
    drawSearches();
    return;
  }
  drawSearches();
  if (!state._searchesRefreshing) {
    state._searchesRefreshing = true;
    API.listSearches().then(d => {
      if (sig(d) !== sig(state.searches)) {
        state.searches = d;
        drawSearches();
      }
    }).catch(() => {}).finally(() => { state._searchesRefreshing = false; });
  }
}

async function renderMatches() {
  const cfg = state.selectedConfig || '';
  // Always fetch when filter changes; otherwise reuse cached + background refresh
  if (state._matchCfg !== cfg) {
    try { state.matches = await API.listMatches(cfg || null); state._matchCfg = cfg; state._matchLimit = null; } catch (e) { state.matches = state.matches || []; }
    drawMatches(cfg);
    return;
  }
  drawMatches(cfg);
  if (!state._matchesRefreshing) {
    state._matchesRefreshing = true;
    API.listMatches(cfg || null).then(d => {
      if (sig(d) !== sig(state.matches)) {
        state.matches = d;
        drawMatches(cfg);
      }
    }).catch(() => {}).finally(() => { state._matchesRefreshing = false; });
  }
}

// ---------- Stats ----------
function drawStats() {
  const s = state.stats || {};
  document.getElementById('content').innerHTML = `
    <h4>Stats</h4>
    <pre class="bg-white p-3 rounded border">${JSON.stringify(s, null, 2)}</pre>
  `;
}
async function renderStats() {
  if (!state.stats) { try { const c = await DB.getSetting('stats'); if (c) state.stats = c; } catch(e){} }
  drawStats();
  API.getStats().then(s => { state.stats = s; DB.setSetting('stats', s).catch(()=>{}); drawStats(); }).catch(()=>{});
}

// ---------- Logs ----------
function drawLogs() {
  const rows = (state.logs||[]).slice(0,20).map(l => `<tr><td>${esc(l.triggered_at||'')}</td><td>${esc(l.search_config_id||'')}</td><td>${l.matches_new||0}</td><td>${(l.duration_seconds||0).toFixed ? (l.duration_seconds||0).toFixed(2) : (l.duration_seconds||0)}</td></tr>`).join('');
  document.getElementById('content').innerHTML = `
    <h4>Logs / Runs</h4>
    <table class="table table-sm"><thead><tr><th>Fecha</th><th>Config</th><th>Nuevos</th><th>Duración</th></tr></thead>
    <tbody>${rows || '<tr><td colspan="4" class="empty">Sin runs</td></tr>'}</tbody></table>
  `;
}
async function renderLogs() {
  drawLogs();
  API.listRuns().then(logs => {
    state.logs = Array.isArray(logs) ? logs : (logs.runs || []);
    drawLogs();
  }).catch(()=>{});
}

// ---------- Settings ----------
function drawSettings() {
  document.getElementById('content').innerHTML = `
    <h4>Settings</h4>
    <div class="mb-3">
      <label class="form-label">API Key</label>
      <input id="set_apikey" class="form-control" value="${esc(state.apiKey)}">
      <button class="btn btn-sm btn-primary mt-2" onclick="saveApiKey()">Guardar key</button>
    </div>
    <div class="mb-3">
      <label class="form-label">Template email</label>
      <textarea id="set_tpl" class="form-control" rows="8">${esc(state.template)}</textarea>
      <button class="btn btn-sm btn-primary mt-2" onclick="saveTemplate()">Guardar template</button>
    </div>
  `;
}
async function renderSettings() {
  drawSettings();
  API.getTemplate().then(tpl => {
    state.template = (tpl && tpl.template) || '';
    const ta = document.getElementById('set_tpl');
    if (ta) ta.value = state.template;
  }).catch(()=>{});
}
function saveApiKey() {
  const v = document.getElementById('set_apikey').value.trim();
  API.setApiKey(v); state.apiKey = v; toast('API key guardada', 'success');
}
async function saveTemplate() {
  const v = document.getElementById('set_tpl').value;
  try { await API.setTemplate(v); toast('Template guardado', 'success'); }
  catch(e){ toast('Error: '+e.message, 'danger'); }
}

// ---------- Router ----------
const renderers = {
  dashboard: renderDashboard,
  stores: renderStores,
  searches: renderSearches,
  matches: renderMatches,
  stats: renderStats,
  logs: renderLogs,
  settings: renderSettings,
};

async function showTab(tab) {
  state.tab = tab;
  try { localStorage.setItem('dh_tab', tab); } catch(e){}
  document.querySelectorAll('#tabs .nav-link').forEach(a => a.classList.toggle('active', a.dataset.tab===tab));
  await renderers[tab]();
}

document.getElementById('tabs').addEventListener('click', (e) => {
  const a = e.target.closest('a[data-tab]');
  if (!a) return;
  e.preventDefault();
  showTab(a.dataset.tab);
});

document.getElementById('btnSync').addEventListener('click', async () => {
  const n = await API.syncQueue();
  toast(n ? `Sync: ${n}` : 'Sin pendientes', 'info');
  await refreshOnline();
  await showTab(state.tab);
});
window.state = state;
window.renderMatches = renderMatches;
async function clearMatches() {
  const cfg = state.selectedConfig || '';
  const msg = cfg ? '¿Borrar todos los resultados de esta búsqueda?' : '¿Borrar TODOS los resultados de TODAS las búsquedas?';
  if (!confirm(msg)) return;
  try {
    await API.deleteMatches(cfg || null);
    state.matches = [];
    state._matchCfg = cfg;
    toast('Resultados borrados', 'success');
    await renderMatches();
  } catch (e) { toast('Error: ' + e.message, 'danger'); }
}
window.clearMatches = clearMatches;
window.loadMoreMatches = loadMoreMatches;
window.showTab = showTab;
window.renderStores = renderStores;
window.renderSearches = renderSearches;
// expose helpers
window.quickRun = quickRun;
window.showStoreForm = showStoreForm;
window.hideStoreForm = hideStoreForm;
window.saveStore = saveStore;
window.editStore = editStore;
window.removeStore = removeStore;
window.testStore = testStore;
window.showSearchForm = showSearchForm;
window.hideSearchForm = hideSearchForm;
window.saveSearch = saveSearch;
window.editSearch = editSearch;
window.removeSearch = removeSearch;
window.toggleSearch = toggleSearch;
window.runSearch = runSearch;
window.saveApiKey = saveApiKey;
window.saveTemplate = saveTemplate;
