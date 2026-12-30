/* Analítica opcional de Orillas. Solo datos de navegación pública; nunca datos de formularios. */
(function () {
  'use strict';
  const KEY = 'orillas.medicion.v1';
  const SITE_ID = '101517050';
  const SITE = 'https://orillas.app';
  const SCRIPT = 'https://static.getclicky.com/js';
  const ROOT_PAGES = new Set(['/', '/paquetes', '/phuket', '/koh-samui', '/chiang-mai',
    '/bangkok', '/partners', '/creditos', '/privacidad']);
  // Solo etiquetas de campaña predefinidas (sin texto libre, identificadores ni códigos de creador).
  const CAMPAIGNS = {
    utm_source: new Set(['google', 'instagram', 'facebook', 'newsletter', 'direct']),
    utm_medium: new Set(['cpc', 'organic', 'social', 'email', 'referral']),
    utm_campaign: new Set(['orillas', 'orillas-2027', 'orillas-verano-2027', 'krabi', 'blog'])
  };
  const HASHES = new Set(['', '#como', '#doors']);
  const canonical = document.querySelector('link[rel="canonical"]');
  const en = document.documentElement.lang === 'en';
  const footer = document.querySelector('footer.foot > .wrap:last-child');
  if (!canonical || !footer || location.origin !== SITE) return;

  function normalizePath(path) {
    if (path === '/index.html') return '/';
    if (path.endsWith('/index.html')) return path.slice(0, -10);
    if (path.endsWith('.html')) return path.slice(0, -5);
    return path;
  }
  function pathAllowed(path) {
    return ROOT_PAGES.has(path) || path === '/blog/' ||
      /^\/blog\/[a-z0-9-]{1,100}\/$/.test(path);
  }
  function safeQuery(url) {
    const seen = new Set();
    for (const [k, v] of url.searchParams) {
      if (!Object.prototype.hasOwnProperty.call(CAMPAIGNS, k) ||
          !CAMPAIGNS[k].has(v) || seen.has(k)) return false;
      seen.add(k);
    }
    return true;
  }
  function safeReferrer(raw) {
    if (!raw) return true;
    try {
      const url = new URL(raw);
      if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) return false;
      if (url.origin === SITE) return pathAllowed(normalizePath(url.pathname)) &&
        safeQuery(url) && HASHES.has(url.hash);
      // No entregar un referente externo con ruta, parámetros o fragmento potencialmente privados.
      return url.pathname === '/' && !url.search && !url.hash;
    } catch (_) { return false; }
  }
  const current = new URL(location.href);
  const route = normalizePath(current.pathname);
  const canonicalURL = new URL(canonical.href);
  const safePage = canonicalURL.origin === SITE && canonicalURL.pathname === route &&
    pathAllowed(route) && safeQuery(current) && HASHES.has(current.hash) && safeReferrer(document.referrer);
  const privacySignal = () => navigator.globalPrivacyControl === true ||
    navigator.doNotTrack === '1' || window.doNotTrack === '1';
  function choice() { try { return localStorage.getItem(KEY); } catch (_) { return null; } }
  function storeChoice(value) {
    try { localStorage.setItem(KEY, value); return choice() === value; } catch (_) { return false; }
  }
  let loaded = false;
  let revoked = false;
  let ready = false;
  let tracker;
  let timer;
  let lastClock = performance.now();
  let lastActivity = lastClock;
  let wasVisible = !document.hidden;
  let activeMs = 0;
  const emitted = new Set();
  const routeName = route === '/' ? 'inicio' : route.replace(/^\/|\/$/g, '').replaceAll('/', '-');
  const permitted = () => safePage && !revoked && choice() === 'yes' && !privacySignal();
  function log(name, title, once) {
    if (!ready || !permitted() || !window.clicky || typeof window.clicky.log !== 'function') return;
    if (once && emitted.has(name)) return;
    if (once) emitted.add(name);
    window.clicky.log('#orillas/' + routeName + '/' + name, title, 'click');
  }
  function clockTick(now) {
    if (wasVisible && ready && permitted()) {
      // Tiempo en pestaña visible y con actividad reciente; nunca extrapolar un intervalo suspendido.
      activeMs += Math.max(0, Math.min(now - lastClock, 10000, lastActivity + 60000 - lastClock));
      for (const seconds of [15, 30, 60, 120, 300]) {
        if (activeMs >= seconds * 1000) log('tiempo-activo-' + seconds + 's',
          'Tiempo activo estimado ' + seconds + ' s', true);
      }
    }
    lastClock = now;
    wasVisible = !document.hidden;
  }
  function activity() {
    clockTick(performance.now());
    lastActivity = lastClock;
  }
  function depth() {
    activity();
    if (document.hidden || !permitted()) return;
    const range = document.documentElement.scrollHeight - window.innerHeight;
    // No equiparar una página corta que no admite scroll con una página leída.
    if (range <= 2) return;
    const pct = Math.max(0, Math.min(100, window.scrollY / range * 100));
    for (const step of [25, 50, 75, 100]) {
      if (pct + (step === 100 ? 0.5 : 0) >= step) log('scroll-' + step, 'Scroll ' + step + '%', true);
    }
  }
  function cta(event) {
    activity();
    const target = event.target instanceof Element &&
      event.target.closest('.wa, .bcta a.cta, [data-go], .door, a.cta');
    if (!target || target.closest('form')) return;
    // No leer href, textos, atributos de formulario ni otros valores del visitante.
    log('cta-consulta', 'Interacción con llamada a la acción', false);
  }
  function stop() {
    ready = false;
    clearInterval(timer);
    if (tracker) tracker.remove();
    window.removeEventListener('scroll', depth);
    window.removeEventListener('pointerdown', activity);
    window.removeEventListener('keydown', activity);
    document.removeEventListener('visibilitychange', visibility);
    document.removeEventListener('click', cta);
  }
  function visibility() { clockTick(performance.now()); }
  function start() {
    if (loaded || !permitted()) return;
    loaded = true;
    window.clicky_custom = {
      href: route + current.search,
      title: document.title,
      cookies_disable: 1, sticky_data_disable: 1, outbound_disable: 1,
      heatmap_disable: 1, osa_disable: 1, history_disable: 1, ping_disable: 1
      // No visitor_consent (activaría datos personales); ni datos personalizados, goals o ingresos.
    };
    tracker = document.createElement('script');
    tracker.async = true;
    tracker.dataset.id = SITE_ID;
    tracker.src = SCRIPT;
    tracker.referrerPolicy = 'origin';
    tracker.addEventListener('load', function () {
      if (!permitted()) return;
      ready = true;
      lastActivity = lastClock = performance.now();
      wasVisible = !document.hidden;
      if (route.startsWith('/blog/') && document.querySelector('script[type="application/ld+json"]') &&
          document.querySelector('article')) log('articulo-visto', 'Vista de artículo', true);
      window.addEventListener('scroll', depth, { passive: true });
      window.addEventListener('pointerdown', activity, { passive: true });
      window.addEventListener('keydown', activity);
      document.addEventListener('visibilitychange', visibility);
      document.addEventListener('click', cta);
      timer = setInterval(() => clockTick(performance.now()), 5000);
    }, { once: true });
    document.head.append(tracker);
  }

  const style = document.createElement('style');
  style.textContent = '.orillas-medicion-preferencias{background:none;border:0;padding:0;color:inherit;font:inherit;text-decoration:underline;cursor:pointer}.orillas-medicion{position:fixed;left:12px;bottom:12px;z-index:55;box-sizing:border-box;width:min(380px,calc(100vw - 88px));max-height:42vh;overflow:auto;padding:12px;border:1px solid #607084;border-radius:12px;background:#fff;color:#243441;box-shadow:0 4px 20px #0003;font:400 13px/1.4 system-ui,sans-serif;text-align:left}.orillas-medicion[hidden]{display:none}.orillas-medicion p{margin:0 0 8px}.orillas-medicion-botones{display:flex;flex-wrap:wrap;gap:6px}.orillas-medicion button{font:600 13px/1.4 system-ui,sans-serif;cursor:pointer;padding:6px 9px;border-radius:6px;border:1px solid #435668;background:#fff;color:#243441}.orillas-medicion button:disabled{opacity:.55;cursor:default}.orillas-medicion button:focus-visible,.orillas-medicion-preferencias:focus-visible{outline:2px solid #ecae4b;outline-offset:2px}.orillas-medicion a{color:#243441;text-decoration:underline}';
  document.head.append(style);
  const panel = document.createElement('aside');
  panel.className = 'orillas-medicion';
  panel.id = 'orillas-medicion';
  panel.setAttribute('aria-label', en ? 'Optional analytics' : 'Medición opcional');
  panel.hidden = true;
  const description = document.createElement('p');
  description.textContent = en
    ? 'Help us improve Orillas with optional Clicky page statistics, without tracking cookies or form data. You can refuse and change your choice anytime.'
    : 'Ayudanos a mejorar Orillas con estadísticas opcionales de navegación de Clicky, sin cookies de seguimiento ni datos de formularios. Podés rechazar y cambiar tu decisión cuando quieras.';
  const privacy = document.createElement('a');
  privacy.href = '/privacidad.html';
  privacy.textContent = en ? ' Privacy details.' : ' Detalles de privacidad.';
  description.append(privacy);
  const actions = document.createElement('div');
  actions.className = 'orillas-medicion-botones';
  const allow = document.createElement('button');
  allow.type = 'button';
  allow.textContent = en ? 'Allow analytics' : 'Aceptar medición';
  const deny = document.createElement('button');
  deny.type = 'button';
  deny.textContent = en ? 'Continue without analytics' : 'Seguir sin medir';
  const info = document.createElement('p');
  info.setAttribute('role', 'status');
  info.hidden = true;
  actions.append(allow, deny);
  panel.append(description, actions, info);
  document.body.append(panel);

  const pref = document.createElement('button');
  pref.type = 'button';
  pref.className = 'orillas-medicion-preferencias';
  pref.setAttribute('aria-controls', panel.id);
  pref.setAttribute('aria-expanded', 'false');
  pref.textContent = en ? 'Analytics preferences' : 'Preferencias de medición';
  footer.append(' · ', pref);
  function show(open) {
    panel.hidden = !open;
    pref.setAttribute('aria-expanded', String(open));
    allow.disabled = privacySignal();
  }
  function explain() {
    info.hidden = false;
    info.textContent = en ? 'Analytics cannot be enabled in this browser.' :
      'No se puede activar la medición en este navegador.';
  }
  pref.addEventListener('click', () => show(panel.hidden));
  allow.addEventListener('click', () => {
    if (privacySignal() || !storeChoice('yes')) { explain(); return; }
    show(false);
    revoked = false;
    if (loaded && !ready) { location.reload(); return; }
    start();
  });
  function revoke() {
    revoked = true;
    stop();
    // Descarta el documento y listeners del proveedor (incluido un script que estuviera cargando).
    if (loaded) location.reload();
  }
  deny.addEventListener('click', () => {
    if (!storeChoice('no')) {
      // No seguir midiendo esta página si falla la escritura de la negativa.
      revoked = true;
      stop();
      try { localStorage.removeItem(KEY); } catch (_) {}
      if (choice() !== 'yes' && loaded) { location.reload(); return; }
      info.hidden = false;
      info.textContent = en ? 'Analytics stopped for this page. Browser could not save this preference.' :
        'Medición detenida en esta página. El navegador no pudo guardar la preferencia.';
      return;
    }
    show(false);
    revoke();
  });
  window.addEventListener('storage', e => {
    if (e.key !== KEY && e.key !== null) return;
    if (choice() !== 'yes') revoke();
    // Una decisión afirmativa en otra pestaña no inicia medición en esta sin un reload.
  });
  window.addEventListener('pageshow', () => { if (loaded && !permitted()) revoke(); });
  if (choice() === 'yes') start();
  else if (choice() !== 'no' && !privacySignal()) show(true);
})();
