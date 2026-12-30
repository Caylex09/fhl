(() => {
  'use strict';
  const data = window.FHL_DATA;
  const icons = {
    brand:'<path d="m8 1.5 6.5 6.5L8 14.5 1.5 8 8 1.5Z"/><path d="m8 5 3 3-3 3-3-3 3-3Z"/>',
    home:'<path d="m2 7 6-5 6 5m-10-1v7h8V6M7 13V9h2v4"/>',
    checklist:'<rect x="3" y="2" width="10" height="12" rx="2"/><path d="m5 8 2 2 4-4"/>',
    people:'<circle cx="6" cy="5" r="2.5"/><path d="M1.5 13v-1A3.5 3.5 0 0 1 5 8.5h2a3.5 3.5 0 0 1 3.5 3.5v1M11 3a2.3 2.3 0 0 1 0 4.5M12.5 9.2a3 3 0 0 1 2 2.8v1"/>',
    gear:'<path d="M4 2.5h8L15 7l-7 7-7-7 3-4.5ZM1 7h14M6.5 2.5 5 7l3 7 3-7-1.5-4.5"/>',
    chevron:'<path d="m6 3 5 5-5 5"/>', down:'<path d="m4 6 4 4 4-4"/>',
    external:'<path d="M9 2h5v5m0-5L7 9m5 0v4H3V4h4"/>',
    download:'<path d="M8 2v8M5 7l3 3 3-3M2 11v3h12v-3"/>',
    plus:'<path d="M8 3v10M3 8h10"/>', close:'<path d="m4 4 8 8m0-8-8 8"/>',
    warning:'<path d="M8 3.5v5.8m0 2.8v.1"/>',
    search:'<circle cx="7" cy="7" r="4.5"/><path d="m10.5 10.5 3 3"/>',
    filter:'<path d="M2 4h12M4 8h8m-6 4h4"/>',
    image:'<rect x="2" y="2.5" width="12" height="11" rx="1.5"/><circle cx="5.5" cy="6" r="1"/><path d="m3 12 3.5-3.5 2 2L11 8l3 3"/>',
    edit:'<path d="m3 10-.5 3.5L6 13 13.5 5.5l-3-3L3 10Zm6-6 3 3"/>',
    check:'<path d="m3 8 3 3 7-7"/>'
  };
  const icon = k => '<span class="icon" aria-hidden="true"><svg viewBox="0 0 16 16">'+(icons[k]||'')+'</svg></span>';
  const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const siteRoot = document.documentElement.dataset.siteRoot;
  // Browsers show directory listings for file: URLs, so link to the entry file when opened offline.
  const pageLink = path => location.protocol === 'file:' ? path.replace(/\/(?=[?#]|$)/, '/index.html') : path;
  const sitePath = path => pageLink(siteRoot + path);
  if (location.protocol === 'file:') {
    document.querySelectorAll('a[href]').forEach(link => {
      const href = link.getAttribute('href');
      if (/^(?:\.{1,2}|[a-z0-9-]+)\//i.test(href)) link.setAttribute('href', pageLink(href));
    });
  }
  const avatar = name => {
    const image = data.people.find(p=>p.name===name)?.avatar;
    return image ? '<img class="avatar" src="'+esc(sitePath(image))+'" width="36" height="36" loading="lazy" alt="">' : '<span class="avatar" aria-hidden="true">'+esc(Array.from(name)[0]||'名')+'</span>';
  };
  document.querySelectorAll('[data-icon]').forEach(el=>{el.innerHTML='<svg viewBox="0 0 16 16">'+(icons[el.dataset.icon]||'')+'</svg>'});
  window.FHL_UI = {icon,esc,avatar,sitePath};
  const home = document.getElementById('home-progress');
  const updateHome = () => {
    if (!home) return;
    try {
      const plans=window.FHL_PLANS, {chars}=plans.load(localStorage);
      const {done,total}=plans.summarize(chars.flatMap(c=>c.items));
      home.textContent=total?done+' / '+total+' 已完成':chars.length?'待设置目标':'暂无计划';
      home.hidden=false;
    } catch { home.hidden=true }
  };
  updateHome();
  addEventListener('pageshow',updateHome);
  addEventListener('storage',updateHome);
})();
