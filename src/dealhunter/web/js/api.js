const API_KEY_STORAGE = 'dh_api_key';
let apiKey = localStorage.getItem(API_KEY_STORAGE) || '';

function setApiKey(k) { apiKey = k || ''; localStorage.setItem(API_KEY_STORAGE, apiKey); }

async function apiFetch(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
  if (apiKey) headers['X-API-Key'] = apiKey;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), opts.timeout || 15000);
  let res;
  try {
    res = await fetch(path, { ...opts, headers, signal: ctrl.signal });
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    const txt = await res.text().catch(() => '');
    throw new Error(txt || res.statusText);
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return res.json();
  return res.text();
}

async function isOnline() {
  try {
    await apiFetch('/health');
    return true;
  } catch (e) {
    return false;
  }
}

// High-level helpers with offline fallback
async function listStores() {
  try {
    const data = await apiFetch('/stores');
    await DB.clear('stores');
    for (const s of data) await DB.put('stores', { ...s, id: s.id || s.store_id || s.name });
    return data;
  } catch (e) {
    return DB.getAll('stores');
  }
}

async function createStore(payload) {
  try {
    const r = await apiFetch('/stores', { method: 'POST', body: JSON.stringify(payload) });
    await DB.put('stores', { ...r, id: r.id || r.store_id || r.name });
    return r;
  } catch (e) {
    const id = payload.id || ('local-' + Date.now());
    const obj = { ...payload, id, _pending: true };
    await DB.put('stores', obj);
    await DB.enqueue({ type: 'store_create', payload: obj });
    return obj;
  }
}

async function updateStore(id, payload) {
  try {
    const r = await apiFetch(`/stores/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
    await DB.put('stores', { ...r, id: r.id || r.store_id || id });
    return r;
  } catch (e) {
    const existing = (await DB.getAll('stores')).find(x => (x.id||x.store_id) === id) || {};
    const obj = { ...existing, ...payload, id, _pending: true };
    await DB.put('stores', obj);
    await DB.enqueue({ type: 'store_update', id, payload });
    return obj;
  }
}

async function deleteStore(id) {
  try {
    await apiFetch(`/stores/${id}`, { method: 'DELETE' });
    await DB.del('stores', id);
  } catch (e) {
    await DB.del('stores', id);
    await DB.enqueue({ type: 'store_delete', id });
  }
}

async function testStore(id) {
  try { return await apiFetch(`/stores/${id}/test`, { method: 'POST' }); }
  catch (e) { return { ok: false, error: e.message }; }
}

async function listSearches() {
  try {
    const data = await apiFetch('/search-configs');
    await DB.clear('searches');
    for (const s of data) await DB.put('searches', { ...s, id: s.id || s.rule_id });
    return data;
  } catch (e) {
    return DB.getAll('searches');
  }
}

async function createSearch(payload) {
  try {
    const r = await apiFetch('/search-configs', { method: 'POST', body: JSON.stringify(payload) });
    await DB.put('searches', { ...r, id: r.id || r.rule_id });
    return r;
  } catch (e) {
    const id = payload.id || ('local-' + Date.now());
    const obj = { ...payload, id, _pending: true };
    await DB.put('searches', obj);
    await DB.enqueue({ type: 'search_create', payload: obj });
    return obj;
  }
}

async function updateSearch(id, payload) {
  try {
    const r = await apiFetch(`/search-configs/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
    await DB.put('searches', { ...r, id: r.id || r.rule_id || id });
    return r;
  } catch (e) {
    const existing = (await DB.getAll('searches')).find(x => (x.id||x.rule_id) === id) || {};
    const obj = { ...existing, ...payload, id, _pending: true };
    await DB.put('searches', obj);
    await DB.enqueue({ type: 'search_update', id, payload });
    return obj;
  }
}

async function deleteSearch(id) {
  try {
    await apiFetch(`/search-configs/${id}`, { method: 'DELETE' });
    await DB.del('searches', id);
  } catch (e) {
    await DB.del('searches', id);
    await DB.enqueue({ type: 'search_delete', id });
  }
}

async function runNow(configIds) {
  return apiFetch('/runs/run-once', { method: 'POST', body: JSON.stringify({ config_ids: configIds }) });
}

async function deleteMatches(configId) {
  const q = configId ? `?config_id=${encodeURIComponent(configId)}` : '';
  const r = await apiFetch('/matches' + q, { method: 'DELETE' });
  // update local cache
  try {
    if (configId) {
      const all = await DB.getAll('matches');
      for (const m of all) { if (m.search_config_id === configId) await DB.del('matches', m.id); }
    } else {
      await DB.clear('matches');
    }
  } catch(e){}
  return r;
}

async function deleteMatch(id) {
  try {
    await apiFetch(`/matches/${id}`, { method: 'DELETE' });
    await DB.del('matches', id);
  } catch (e) {
    await DB.del('matches', id);
  }
}

async function listMatches(configId, limit = null) {
  const lim = limit || (configId ? 50 : 200);
  const q = configId ? `?config_id=${encodeURIComponent(configId)}&limit=${lim}` : `?limit=${lim}`;
  try {
    const data = await apiFetch('/matches' + q);
    // Accumulate in cache (upsert) so other configs' results survive
    for (const m of data) await DB.put('matches', { ...m, id: m.id });
    return data;
  } catch (e) {
    let all = await DB.getAll('matches');
    if (configId) all = all.filter(m => m.search_config_id === configId);
    return all;
  }
}

async function getStats() {
  try { return await apiFetch('/stats'); } catch (e) { return null; }
}

async function getLogs() {
  try { return await apiFetch('/logs'); } catch (e) { return { lines: [] }; }
}
async function listRuns(configId) {
  const q = configId ? `?config_id=${encodeURIComponent(configId)}&limit=100` : '?limit=100';
  try { return await apiFetch('/runs' + q); } catch (e) { return []; }
}

async function getTemplate() {
  try { return await apiFetch('/notification-template'); } catch (e) { return { template: '' }; }
}

async function setTemplate(tpl) {
  try { return await apiFetch('/notification-template', { method: 'PUT', body: JSON.stringify({ template: tpl }) }); }
  catch (e) { await DB.setSetting('template', tpl); return { template: tpl, _pending: true }; }
}

async function syncQueue() {
  const q = await DB.getQueue();
  if (!q.length) return 0;
  let done = 0;
  for (const item of q) {
    try {
      if (item.type === 'store_create') await apiFetch('/stores', { method: 'POST', body: JSON.stringify(item.payload) });
      else if (item.type === 'store_update') await apiFetch(`/stores/${item.id}`, { method: 'PUT', body: JSON.stringify(item.payload) });
      else if (item.type === 'store_delete') await apiFetch(`/stores/${item.id}`, { method: 'DELETE' });
      else if (item.type === 'search_create') await apiFetch('/search-configs', { method: 'POST', body: JSON.stringify(item.payload) });
      else if (item.type === 'search_update') await apiFetch(`/search-configs/${item.id}`, { method: 'PUT', body: JSON.stringify(item.payload) });
      else if (item.type === 'search_delete') await apiFetch(`/search-configs/${item.id}`, { method: 'DELETE' });
      done++;
    } catch (e) { /* stop on first failure */ break; }
  }
  if (done === q.length) await DB.clearQueue();
  else {
    // remove done items from front
    const remaining = q.slice(done);
    await DB.clearQueue();
    for (const r of remaining) await DB.enqueue(r);
  }
  return done;
}

window.API = { setApiKey, apiFetch, isOnline, listStores, createStore, updateStore, deleteStore, testStore,
  listSearches, createSearch, updateSearch, deleteSearch, runNow, listMatches, deleteMatches, deleteMatch, getStats, getLogs, listRuns,
  getTemplate, setTemplate, syncQueue };
