async function init() {
  // Load cached data from IndexedDB first (instant, no network)
  try { const c = await DB.getAll('stores'); if (c && c.length) window.state.stores = c; } catch(e){}
  try { const c = await DB.getAll('searches'); if (c && c.length) window.state.searches = c; } catch(e){}
  try { const c = await DB.getAll('matches'); if (c && c.length) window.state.matches = c; } catch(e){}
  let savedTab = 'dashboard';
  try { savedTab = localStorage.getItem('dh_tab') || 'dashboard'; } catch(e){}
  if (!renderers[savedTab]) savedTab = 'dashboard';
  await showTab(savedTab);
  // Online check + refresh in background (fire-and-forget)
  refreshOnline().then(() => {
    API.listStores().then(d => { if (sig(d)!==sig(window.state.stores)) { window.state.stores = d; if (window.state.tab==='stores') renderStores(); } }).catch(()=>{});
    API.listSearches().then(d => { if (sig(d)!==sig(window.state.searches)) { window.state.searches = d; if (window.state.tab==='searches') renderSearches(); } }).catch(()=>{});
    API.listMatches().then(d => { if (sig(d)!==sig(window.state.matches)) { window.state.matches = d; if (window.state.tab==='matches') renderMatches(); } }).catch(()=>{});
  }).catch(()=>{});
  // periodic online check (only when tab visible, every 60s)
  setInterval(async () => {
    if (document.hidden) return;
    const was = window.state.online;
    await refreshOnline();
    if (!was && window.state.online) await showTab(window.state.tab);
  }, 60000);
}
init();
