// Cloudflare Pages Function: recibe los formularios del sitio y los manda por correo con Brevo.
// La casilla de destino (LEAD_TO) y la clave (BREVO_API_KEY) se cargan como variables
// cifradas del proyecto en Cloudflare: nunca aparecen en el código público del sitio.
const SENDER = { name: "Orillas", email: "commercial@shanti-collective.com" };
const clean = (s, n) => String(s || "").replace(/[\u0000-\u0008\u000b-\u001f]/g, "").slice(0, n);
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json; charset=utf-8" } });

export async function onRequestPost({ request, env }) {
  let b = {};
  try { b = await request.json(); } catch (e) { b = {}; }
  if (b.web) return json(200, { ok: true }); // trampa para robots
  const asunto = clean(b.asunto, 120), texto = clean(b.texto, 4000), correo = clean(b.correo, 200);
  if (!asunto || !texto) return json(400, { ok: false });
  if (!env.BREVO_API_KEY || !env.LEAD_TO) return json(503, { ok: false, preview: true });
  const msg = { sender: SENDER, to: [{ email: env.LEAD_TO }], subject: asunto, textContent: texto };
  if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo)) msg.replyTo = { email: correo };
  try {
    const r = await fetch("https://api.brevo.com/v3/smtp/email", {
      method: "POST",
      headers: { "api-key": env.BREVO_API_KEY, "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify(msg),
    });
    return json(r.ok ? 200 : 502, { ok: r.ok });
  } catch (e) { return json(502, { ok: false }); }
}

export function onRequest() {
  return new Response(JSON.stringify({ ok: false }), { status: 405, headers: { Allow: "POST", "content-type": "application/json" } });
}
