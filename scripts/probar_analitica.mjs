// Ensayo de navegador sin ningún tráfico real. Instalar Playwright en un directorio temporal
// y ejecutar: PLAYWRIGHT_MODULE=/ruta/node_modules/playwright CHROME_PATH=/ruta/chrome node scripts/probar_analitica.mjs
// Se usa la salida real de scripts/armar.sh y un doble local del código público del proveedor.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync, existsSync } from 'node:fs';
import { extname, resolve, join } from 'node:path';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = resolve('_salida/public');
const type = { '.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon' };
const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH });
let checks = 0;
const pass = label => { checks++; console.log('PASS', label); };
const pageUrl = 'https://orillas.app';
const vendor = 'https://static.getclicky.com/js';
const KEY = 'orillas.medicion.v1';
async function ctx(visitOpts = {}) {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, ...visitOpts });
  const requests = [];
  await context.route('**/*', async r => {
    const req = r.request();
    const url = new URL(req.url());
    if (req.url() === vendor) {
      requests.push(req.url());
      return r.fulfill({ contentType: 'application/javascript', body: 'window.__clickyInit={...window.clicky_custom}; window.__eventLog=[]; window.clicky={log:(...args)=>window.__eventLog.push(args)};' });
    }
    if (url.hostname.includes('getclicky') || url.hostname.includes('clicky.com')) {
      requests.push(req.url()); return r.abort();
    }
    if (url.origin === pageUrl && req.method() === 'GET') {
      let f = join(root, url.pathname.endsWith('/') ? url.pathname + 'index.html' : url.pathname);
      if (!existsSync(f) && !extname(f)) f += '.html';
      if (existsSync(f)) return r.fulfill({ contentType: type[extname(f)] || 'application/octet-stream', body: readFileSync(f) });
    }
    return r.abort();   // fotos, fuentes y cualquier endpoint real están bloqueados
  });
  return { context, requests, page: await context.newPage() };
}
try {
  const a = await ctx();
  a.page.on('pageerror', err => { throw err; });
  await a.page.goto(pageUrl, { waitUntil: 'domcontentloaded' });
  await a.page.getByRole('button', { name: 'Aceptar medición' }).waitFor();
  assert.equal(a.requests.length, 0);
  pass('sin decisión: cero solicitudes a Clicky');
  await a.page.getByRole('button', { name: 'Seguir sin medir' }).click();
  assert.equal(await a.page.evaluate(k => localStorage.getItem(k), KEY), 'no');
  await a.page.goto(pageUrl + '/paquetes', { waitUntil: 'domcontentloaded' });
  assert.equal(a.requests.length, 0);
  pass('rechazo persiste en otra página sin solicitudes');
  await a.page.clock.install();
  await a.page.getByRole('button', { name: 'Preferencias de medición' }).click();
  await a.page.getByRole('button', { name: 'Aceptar medición' }).click();
  await a.page.waitForFunction(() => !!window.clicky);
  assert.equal(a.requests.length, 1);
  assert.deepEqual(await a.page.evaluate(() => window.__clickyInit), {
    href: '/paquetes', title: await a.page.title(), cookies_disable: 1, sticky_data_disable: 1,
    outbound_disable: 1, heatmap_disable: 1, osa_disable: 1, history_disable: 1, ping_disable: 1
  });
  pass('aceptación explícita: única carga e indicadores de privacidad, URL canónica');
  await a.page.evaluate(() => window.scrollTo({top:0,behavior:'instant'}));
  await a.page.clock.runFor(250);
  await a.page.evaluate(() => window.scrollTo({top:document.scrollingElement.scrollHeight,behavior:'instant'}));
  await a.page.clock.runFor(250);
  // El reloj virtual de Chromium no programa siempre el scroll automáticamente;
  // emitir el evento tras el desplazamiento real comprueba el listener con la geometría real.
  await a.page.evaluate(() => { assertScrollReachedBottom(); dispatchEvent(new Event('scroll')); function assertScrollReachedBottom() { if (scrollY < document.scrollingElement.scrollHeight - innerHeight - 2) throw new Error('No llegó al final'); } });
  assert.ok((await a.page.evaluate(() => window.__eventLog)).some(e => e[0].endsWith('scroll-100')));
  await a.page.evaluate(() => window.scrollTo({top:0,behavior:'instant'}));
  await a.page.clock.runFor(250);
  await a.page.evaluate(() => window.scrollTo({top:document.scrollingElement.scrollHeight,behavior:'instant'}));
  await a.page.clock.runFor(250);
  await a.page.evaluate(() => dispatchEvent(new Event('scroll')));
  const logs = await a.page.evaluate(() => window.__eventLog);
  for (const n of [25, 50, 75, 100]) assert.equal(logs.filter(x => x[0].endsWith('scroll-' + n)).length, 1);
  pass('scroll 25/50/75/100 una vez cada uno');
  await a.page.clock.runFor(35000);
  const time = await a.page.evaluate(() => window.__eventLog);
  assert.ok(time.some(e => e[0].endsWith('tiempo-activo-15s')));
  pass('milestone de tiempo activo estimado');
  await a.page.locator('[data-go]').first().evaluate(e => { e.addEventListener('click', e => e.preventDefault(), { once: true }); });
  await a.page.locator('[data-go]').first().click();
  assert.ok((await a.page.evaluate(() => window.__eventLog)).some(e => e[0].endsWith('cta-consulta')));
  pass('CTA genérico sin destino ni form');
  const before = a.requests.length;
  await a.page.getByRole('button', { name: 'Preferencias de medición' }).click();
  await Promise.all([a.page.waitForNavigation({ waitUntil: 'domcontentloaded' }), a.page.getByRole('button', { name: 'Seguir sin medir' }).click()]);
  assert.equal(a.requests.length, before);
  assert.equal(await a.page.evaluate(() => typeof window.clicky), 'undefined');
  pass('revocación: recarga, sin código del proveedor');
  await a.context.close();

  const b = await ctx();
  await b.context.addInitScript(k => localStorage.setItem(k, 'yes'), KEY);
  await b.page.goto(pageUrl + '/?utm_source=google&utm_medium=cpc&utm_campaign=orillas', { waitUntil: 'domcontentloaded' });
  await b.page.waitForFunction(() => !!window.clicky);
  assert.equal(await b.page.evaluate(() => window.__clickyInit.href), '/?utm_source=google&utm_medium=cpc&utm_campaign=orillas');
  pass('UTM predefinido se conserva');
  const bcount = b.requests.length;
  for (const url of ['/?token=secreto-ficticio', '/?utm_source=persona%40ejemplo.test', '/?ref=creador-ficticio', '/#token-ficticio']) {
    await b.page.goto(pageUrl + url, { waitUntil: 'domcontentloaded' });
    assert.equal(await b.page.evaluate(() => typeof window.clicky), 'undefined');
    assert.equal(b.requests.length, bcount);
  }
  pass('query/hash desconocidos, correo/tokens/código de creador: cero cargas');
  await b.page.goto(pageUrl + '/', { referer: 'https://example.test/privado?email=falso%40example.test', waitUntil: 'domcontentloaded' });
  assert.equal(b.requests.length, bcount);
  pass('referrer externo con ruta/query privada: cero cargas');
  await b.context.close();

  const c = await ctx();
  await c.context.addInitScript(k => { localStorage.setItem(k, 'yes'); Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true}); }, KEY);
  await c.page.goto(pageUrl, { waitUntil: 'domcontentloaded' });
  assert.equal(c.requests.length, 0);
  pass('Global Privacy Control gana a un consentimiento guardado');
  await c.context.close();

  const d = await ctx();
  await d.context.addInitScript(k => localStorage.setItem(k, 'yes'), KEY);
  await d.page.goto(pageUrl + '/blog/cuatro-islas-desde-ao-nang/', { waitUntil: 'domcontentloaded' });
  await d.page.waitForFunction(() => !!window.clicky);
  assert.ok((await d.page.evaluate(() => window.__eventLog)).some(e => e[0].endsWith('articulo-visto')));
  pass('artículo generado por cron: misma guarda y evento vista');
  await d.context.close();
  console.log('TOTAL:', checks, 'pruebas de navegador; red totalmente interceptada; sin validar payload real de Clicky.');
} finally { await browser.close(); }
