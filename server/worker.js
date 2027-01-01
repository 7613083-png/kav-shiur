// השרת שהקו פונה אליו בזמן שיחה. /<KEY>/hi: ברכה בשם, פעם אחת לכל מספר רשום. /<KEY>/now: מי על הקו עכשיו.
// הסודות YEMOT_TOKEN ו-KEY נשמרים ב-Cloudflare בלבד. אין כאן לוגים, כדי לא לשמור שמות ומספרים.
const API = 'https://www.call2all.co.il/ym/api/';
const PLACE = { 1: 'בהודעות', 2: 'בהקלטת הודעה', 3: 'בצינתוקים', 4: 'באלפון', 5: 'באזור האישי', 6: 'בהשארת הודעה למנהלים', 7: 'בהסבר על הקו', 9: 'בתפריט הניהול', 99: 'בקו הישן' };
const HOME = 'go_to_folder=/';
const clean = s => String(s || '').replace(/[^א-ת0-9a-zA-Z ]/g, ' ').replace(/\s+/g, ' ').trim();

async function call(env, method, p = {}) {
  const r = await fetch(API + method, { method: 'POST', body: new URLSearchParams({ token: env.YEMOT_TOKEN, ...p }), signal: AbortSignal.timeout(6000) });
  return r.json();
}
const files = async env => new Set(((await call(env, 'GetIVR2Dir', { path: 'ivr2:Data/hi' })).files || []).map(f => f.name.replace(/\.wav$/, '')));
const entries = async (env, id) => (await call(env, 'GetTemplateEntries', { templateId: id })).entries || [];

async function hi(env, phone) {
  const [wait, have] = await Promise.all([entries(env, env.WAIT_ID), files(env)]);
  const mine = wait.filter(e => e.phone === phone);
  if (!mine.length) return HOME;
  // קודם מסירים מרשימת הממתינים ורק אז מברכים, כדי שהברכה לא תחזור
  const rest = wait.filter(e => e.phone !== phone && !e.blocked);
  const r = rest.length
    ? await call(env, 'UploadPhoneList', { templateId: env.WAIT_ID, updateType: 'NEW', data: rest.map(e => `${e.phone},${clean(e.name)}`).join('\n') })
    : await call(env, 'ClearTemplateEntries', { templateId: env.WAIT_ID });
  if (r.responseStatus !== 'OK') return HOME;
  const name = have.has(phone) ? `f-/Data/hi/${phone}` : clean(mine[0].name) && `t-${clean(mine[0].name)}`;
  return name ? `id_list_message=f-/Data/hi/hello.${name}&${HOME}` : HOME;
}

async function now(env, me) {
  const [live, have, all] = await Promise.all([call(env, 'GetIncomingCalls'), files(env), entries(env, env.LIST_ID)]);
  const names = Object.fromEntries(all.map(e => [e.phone, clean(e.name)]));
  const L = (live.calls || []).map(c => ({ n: String(c.callerIdNum || c.phone || c.callerId || ''), p: String(c.path || '').replace(/^\//, '').split('/')[0] })).filter(c => c.n !== me);
  const out = L.length ? ['f-/Data/hi/now', `n-${L.length}`] : ['f-/Data/hi/none'];
  for (const c of L.slice(0, 30)) {
    out.push(have.has(c.n) ? `f-/Data/hi/${c.n}` : names[c.n] ? `t-${names[c.n]}` : /^\d+$/.test(c.n) ? `d-${c.n}` : 't-מספר חסוי', `t-${PLACE[c.p] || 'בתפריט הראשי'}`);
  }
  if (L.length) out.push('f-/Data/hi/end');
  return `id_list_message=${out.join('.')}&go_to_folder=/9`;
}

export default {
  async fetch(req, env) {
    const u = new URL(req.url), [, key, what] = u.pathname.split('/');
    if (!env.KEY || key !== env.KEY) return new Response('not found', { status: 404 });
    const phone = u.searchParams.get('ApiPhone') || '';
    let t = HOME;
    // כל תקלה מחזירה את המתקשר לתפריט הרגיל
    try { if (what === 'hi') t = await hi(env, phone); else if (what === 'now') { t = 'go_to_folder=/9'; t = await now(env, phone); } } catch {}
    return new Response(t, { headers: { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store' } });
  },
};
