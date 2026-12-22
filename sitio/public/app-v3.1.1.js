(function(){
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
  // Brillo del sol sobre el agua
  var gl = document.querySelector('.glints');
  if (gl) { for (var n=0;n<60;n++){ var sp=document.createElement('span'); sp.className='g'; sp.style.left=((n*37)%100)+'%'; sp.style.top=(58+((n*53)%38))+'%'; sp.style.animationDelay=((n*0.37)%3).toFixed(2)+'s'; gl.appendChild(sp);} }
  // Fondo: fotos que rotan con zoom lento
  var slides = Array.prototype.slice.call(document.querySelectorAll('.bg .slide'));
  var i = 0, timer = null;
  function show(n){ slides.forEach(function(s,k){ s.classList.toggle('on', k===n); }); }
  function start(){ stop(); if (!slides.length) return; show(i); if (reduce && reduce.matches) return; timer = setInterval(function(){ i=(i+1)%slides.length; show(i); }, 8000); }
  function stop(){ if (timer) { clearInterval(timer); timer=null; } }
  start();
  if (reduce && reduce.addEventListener) reduce.addEventListener('change', start);
  // Código de creador (?ref=nombre), 30 días
  try {
    var ref = new URLSearchParams(location.search).get('ref');
    if (ref && /^[a-z0-9_-]{2,40}$/i.test(ref)) localStorage.setItem('ref', JSON.stringify({v:ref, t:Date.now()}));
  } catch(e){}
  function getRef(){ try { var r = JSON.parse(localStorage.getItem('ref')||'null'); if (r && Date.now()-r.t < 30*864e5) return r.v; } catch(e){} return ''; }
  // Puertas del onboarding
  var doors = document.getElementById('doors');
  function open(k){
    if (!doors) return;
    doors.hidden = true;
    document.querySelectorAll('.flow').forEach(function(f){ f.hidden = f.id !== 'flow-'+k; });
    var f = document.getElementById('flow-'+k); if (f) { var h=f.querySelector('h2'); if(h){h.tabIndex=-1;h.focus();} }
  }
  function home(){ if (!doors) return; doors.hidden = false; document.querySelectorAll('.flow').forEach(function(f){ f.hidden = true; }); }
  document.querySelectorAll('[data-door]').forEach(function(b){ b.addEventListener('click', function(){ open(b.getAttribute('data-door')); }); });
  document.querySelectorAll('[data-back]').forEach(function(b){ b.addEventListener('click', home); });
  if (location.hash === '#doors' && sessionStorage.getItem('go')) { open(sessionStorage.getItem('go')); sessionStorage.removeItem('go'); }
  document.querySelectorAll('[data-go]').forEach(function(a){ a.addEventListener('click', function(){ sessionStorage.setItem('go', a.getAttribute('data-go')); if (a.getAttribute('data-pkg')) sessionStorage.setItem('pkg', a.getAttribute('data-pkg')); }); });
  // Paquete elegido en Paquetes: se precarga en el formulario de viajero
  try { var pk = sessionStorage.getItem('pkg'), ps = document.getElementById('v-paq'); if (pk && ps) { Array.prototype.forEach.call(ps.options, function(o){ if (o.text === pk) ps.value = o.value; }); sessionStorage.removeItem('pkg'); } } catch(e){}
  // «¿Qué te imaginás?» solo si no eligió paquete
  (function(){ var ps = document.getElementById('v-paq'), tp = document.getElementById('v-tipo'); if (!ps || !tp) return; var box = tp.closest('.f');
    function sync(){ box.hidden = ps.value !== 'Todavía no sé'; } ps.addEventListener('change', sync); sync(); })();
  // Estilos del botón de WhatsApp y de la trampa para robots
  var st = document.createElement('style');
  st.textContent = '.hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}.wa{position:fixed;right:18px;bottom:18px;z-index:50;background:#25D366;color:#073b1f;font-weight:600;text-decoration:none;padding:12px 18px;border-radius:999px;min-height:48px;display:inline-flex;align-items:center;gap:8px;box-shadow:0 6px 20px rgba(0,0,0,.25)}body:has(.wa) .foot{padding-bottom:64px}@media (max-width:600px){.wa{padding:0;width:52px;height:52px;justify-content:center;right:14px;bottom:14px}.wa .wa-t{display:none}}.wa:focus-visible{outline:3px solid #fff;outline-offset:2px}.cta[disabled]{opacity:.6;cursor:wait}';
  document.head.appendChild(st);
  document.querySelectorAll('form.flow').forEach(function(f){
    var d = document.createElement('div'); d.className = 'hp'; d.setAttribute('aria-hidden','true');
    d.innerHTML = '<label>Dejá este campo vacío<input name="web" tabindex="-1" autocomplete="off"></label>';
    f.insertBefore(d, f.querySelector('.notice'));
  });
  // Envío: el formulario manda por detrás (correo oculto); WhatsApp como botón aparte
  var cfg = window.SITE_CONFIG || {};
  var wa = cfg.whatsapp ? 'https://wa.me/' + String(cfg.whatsapp).replace(/\D/g,'') : '';
  function say(note, t){ if (note) { note.hidden = false; note.textContent = t; } }
  function send(subject, text, note, correo, btn, okText){
    var r = getRef(); if (r) text += '\nCódigo de creador: ' + r;
    if (btn) btn.disabled = true;
    fetch('/api/solicitud', { method:'POST', headers:{'content-type':'application/json'}, body: JSON.stringify({asunto:subject, texto:text, correo:correo||'', web:''}) })
      .then(function(res){
        if (res.ok) return say(note, okText || '¡Listo! Recibimos tu mensaje.');
        if (res.status === 503) return say(note, 'Vista previa: el envío se activa cuando el sitio se publique. No se envió nada.');
        say(note, wa ? 'No pudimos enviarlo. Probá de nuevo o escribinos por WhatsApp.' : 'No pudimos enviarlo. Probá de nuevo en un rato.');
      })
      .catch(function(){ say(note, 'No pudimos enviarlo. Revisá tu conexión y probá de nuevo.'); })
      .then(function(){ if (btn) btn.disabled = false; });
  }
  // WhatsApp: solo en las páginas en español (los socios escriben por correo)
  if (wa && document.documentElement.lang !== 'en') {
    var wl = document.querySelector('form[data-subject]');
    var waText = wl ? '¡Hola, Orillas! Quiero anotarme para viajar a ' + wl.getAttribute('data-subject').replace('Lista de espera: ','') + '.' : (location.pathname.indexOf('paquetes') > -1 ? 'Hola, Orillas. Quiero consultar por los paquetes de Krabi.' : '¡Hola, Orillas! Quiero consultar por un viaje a Krabi.');
    var rc = getRef(); if (rc) waText += ' (código de creador: ' + rc + ')';
    var b = document.createElement('a');
    b.className = 'wa'; b.href = wa + '?text=' + encodeURIComponent(waText);
    b.target = '_blank'; b.rel = 'noopener';
    b.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8s-.4-.1-.6.1-.7.8-.8 1-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.2-.4.2-.4.7-1.2.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.2 5.2 0 0 0 1.1 2.8 11.9 11.9 0 0 0 4.6 4c1.7.7 2.4.8 3.2.7a2.8 2.8 0 0 0 1.8-1.3 2.3 2.3 0 0 0 .2-1.3c-.1-.1-.3-.2-.5-.3z"/></svg><span class="wa-t">WhatsApp</span>'; b.setAttribute('aria-label', 'Escribinos por WhatsApp');
    document.body.appendChild(b);
  }
  document.querySelectorAll('form.flow').forEach(function(f){
    f.addEventListener('submit', function(ev){
      ev.preventDefault();
      var hp = f.querySelector('input[name="web"]'); if (hp && hp.value) return;
      if (!f.reportValidity()) return;
      var lines = [f.getAttribute('data-intro') || ('Hola, me sumo como ' + f.getAttribute('data-role') + '.')];
      f.querySelectorAll('.f').forEach(function(d){ if (d.hidden) return; var l=d.querySelector('label'), x=d.querySelector('input,select'); if (x && x.value) lines.push(l.textContent + ': ' + x.value); });
      var em = f.querySelector('input[type="email"]');
      var pq = f.querySelector('#v-paq'); var subj = f.getAttribute('data-subject') || ('Consulta desde el sitio: ' + f.getAttribute('data-role') + (pq && pq.value !== 'Todavía no sé' ? ' · ' + pq.value : ''));
      send(subj, lines.join('\n'), f.querySelector('.notice'), em ? em.value : '', f.querySelector('button[type="submit"]'), f.getAttribute('data-ok'));
    });
  });
})();
