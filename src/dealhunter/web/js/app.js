async function init() {
  await refreshOnline();
  // initial data
  try { window.state.stores = await API.listStores(); } catch(e){}
  try { window.state.searches = await API.listSearches(); } catch(e){}
  try { window.state.matches = await API.listMatches(); } catch(e){}
  let savedTab = 'dashboard';
try { savedTab = localStorage.getItem('dh_tab') || 'dashboard'; } catch(e){}
if (!renderers[savedTab]) savedTab = 'dashboard';
await showTab(savedTab);
  // periodic online check
  setInterval(async () => {
    const was = window.state.online;
    await refreshOnline();
    if (!was && window.state.online) await showTab(window.state.tab);
  }, 10000);
}
init();
