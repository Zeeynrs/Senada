"""The guest page of Listen together (see remote.py): one self-contained HTML file, no outside
files. Friends see the song, the queue and the lyrics, and search for songs to add with their
name; nothing on it plays, pauses or skips."""

GUEST_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0d0d0f">
<title>Senada · Listen together</title>
<style>
  :root { --bg:#0d0d0f; --panel:#16161b; --ink:#f5f5f7; --dim:#9898a6; --line:#282830; --hi:#ff2d55; }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  html,body { margin:0; height:100%; background:var(--bg); color:var(--ink);
              font-family:system-ui,-apple-system,sans-serif; overscroll-behavior:none; }
  body { display:flex; flex-direction:column; align-items:center;
         padding:12px 16px max(16px,env(safe-area-inset-bottom)); }
  .wrap { position:relative; width:100%; max-width:440px; flex:1; min-height:0;
          display:flex; flex-direction:column; gap:12px; }
  .bg { position:fixed; inset:0; background-size:cover; background-position:center;
        filter:blur(70px) brightness(.32); transform:scale(1.2); opacity:.8; pointer-events:none; }
  .top { display:flex; align-items:center; justify-content:space-between; gap:10px; }
  .brand { font-size:13px; color:var(--dim); font-weight:600; letter-spacing:.02em; }
  .me { font:600 13px/1 inherit; color:var(--ink); background:rgba(255,255,255,.08); border:1px solid var(--line);
        border-radius:99px; padding:7px 12px; cursor:pointer; }
  .tabs { display:grid; grid-template-columns:repeat(3,1fr); gap:6px; background:rgba(255,255,255,.06);
          border:1px solid var(--line); border-radius:14px; padding:4px; flex-shrink:0; }
  .tab { height:34px; border:0; border-radius:10px; background:none; color:var(--dim);
         font:600 13px/1 inherit; cursor:pointer; }
  .tab.active { background:var(--ink); color:#000; }
  .view { display:none; flex:1; min-height:0; flex-direction:column; gap:12px; }
  .view.active { display:flex; }
  .now { display:flex; gap:14px; align-items:center; }
  .art { width:96px; height:96px; flex-shrink:0; border-radius:14px; background:var(--panel); overflow:hidden;
         display:grid; place-items:center; box-shadow:0 12px 30px rgba(0,0,0,.5); }
  .art img { width:100%; height:100%; object-fit:cover; display:block; }
  .art svg { width:36%; opacity:.25; fill:currentColor; }
  .titles { flex:1; min-width:0; }
  .name { font-size:19px; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .artist { font-size:14px; color:var(--dim); margin-top:3px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .prog { height:4px; border-radius:4px; background:var(--line); margin-top:12px; overflow:hidden; }
  .prog i { display:block; height:100%; width:0; background:var(--ink); transition:width .9s linear; }
  .h { font-size:12px; font-weight:700; color:var(--dim); text-transform:uppercase; letter-spacing:.08em; margin:4px 2px 0; }
  .scroll { flex:1; min-height:0; overflow-y:auto; padding:0 2px 12px; }
  .row { display:flex; align-items:center; gap:10px; padding:9px 8px; border-radius:12px; }
  .row.mine { background:rgba(255,255,255,.05); }
  .thumb { width:44px; height:44px; flex-shrink:0; border-radius:8px; background:var(--panel); object-fit:cover; }
  .info { flex:1; min-width:0; }
  .t { font-size:14px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .s { font-size:12px; color:var(--dim); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px; }
  .by { color:var(--hi); }
  .add { width:38px; height:38px; flex-shrink:0; border-radius:50%; border:0; background:var(--ink); color:#000;
         font:700 20px/1 inherit; cursor:pointer; }
  .add.done { background:rgba(255,255,255,.12); color:var(--ink); font-size:15px; }
  .add:active { transform:scale(.92); }
  form { display:flex; gap:8px; }
  input[type=search], input[type=text] { flex:1; min-width:0; height:44px; border-radius:12px; border:1px solid var(--line);
         background:var(--panel); color:var(--ink); padding:0 14px; font:15px inherit; outline:none; }
  .go { height:44px; padding:0 16px; border-radius:12px; border:0; background:var(--ink); color:#000;
        font:700 14px inherit; cursor:pointer; }
  .empty { text-align:center; color:var(--dim); padding:28px 16px; font-size:14px; }
  .lyr-line { padding:8px 10px; border-radius:10px; color:var(--dim); font-size:16px; line-height:1.45; }
  .lyr-line.on { color:var(--ink); font-weight:700; font-size:18px; background:rgba(255,255,255,.07); }
  .lyr-sub { font-size:12px; color:var(--dim); margin-top:2px; font-weight:400; }
  .lyr-bg { font-size:12px; color:var(--dim); opacity:.78; margin-top:2px; font-weight:500; }
  .toast { position:fixed; left:50%; bottom:max(24px,env(safe-area-inset-bottom)); transform:translate(-50%,20px);
           background:var(--ink); color:#000; padding:11px 16px; border-radius:12px; font:600 14px inherit;
           opacity:0; pointer-events:none; transition:opacity .2s, transform .2s; max-width:90vw; text-align:center; }
  .toast.show { opacity:1; transform:translate(-50%,0); }
  .join { position:fixed; inset:0; background:rgba(13,13,15,.96); display:none; align-items:center; justify-content:center;
          padding:24px; z-index:5; }
  .join.show { display:flex; }
  .card { width:100%; max-width:360px; display:flex; flex-direction:column; gap:14px; text-align:center; }
  .card h1 { font-size:22px; margin:0; }
  .card p { color:var(--dim); margin:0; font-size:14px; line-height:1.5; }
</style>
</head>
<body>
<div class="bg" id="bg"></div>
<div class="join" id="join">
  <form class="card" onsubmit="event.preventDefault(); saveName();">
    <h1>Listen together</h1>
    <p>Add songs to the queue of the Senada that is playing here. What should the others see as your name?</p>
    <input type="text" id="name-in" maxlength="24" placeholder="Your name" autocomplete="nickname">
    <button class="go" type="submit">Join</button>
  </form>
</div>
<div class="wrap">
  <div class="top">
    <div class="brand">Senada · Listen together</div>
    <button class="me" id="me" onclick="askName()"></button>
  </div>
  <div class="tabs">
    <button class="tab active" id="tab-now" onclick="setTab('now')">Now</button>
    <button class="tab" id="tab-add" onclick="setTab('add')">Add songs</button>
    <button class="tab" id="tab-lyrics" onclick="setTab('lyrics')">Lyrics</button>
  </div>

  <div class="view active" id="v-now">
    <div>
      <div class="now">
        <div class="art" id="art"><svg viewBox="0 0 24 24"><path d="M12 3v10.55A4 4 0 1 0 14 17V7h4V3h-6z"/></svg></div>
        <div class="titles"><div class="name" id="title">Senada</div><div class="artist" id="artist">Nothing playing</div></div>
      </div>
      <div class="prog"><i id="prog"></i></div>
    </div>
    <div class="h">Up next</div>
    <div class="scroll" id="queue"><div class="empty">Nothing waiting yet. Add a song!</div></div>
  </div>

  <div class="view" id="v-add">
    <form onsubmit="event.preventDefault(); search();">
      <input type="search" id="q" placeholder="Song or artist" enterkeyhint="search">
      <button class="go" type="submit">Search</button>
    </form>
    <div class="scroll" id="results"><div class="empty">Search for a song to add it to the queue.</div></div>
  </div>

  <div class="view" id="v-lyrics">
    <div class="scroll" id="lyr-list"><div class="empty">Waiting for lyrics…</div></div>
  </div>
</div>
<div class="toast" id="toast"></div>

<script>
const $ = id => document.getElementById(id);
const key = new URLSearchParams(location.search).get('k') || '';
const api = p => p + (p.includes('?') ? '&' : '?') + 'k=' + encodeURIComponent(key);
const esc = s => String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const store = {
  get(k) { try { return localStorage.getItem(k) || ''; } catch (e) { return this[k] || ''; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { this[k] = v; } }
};
let device = store.get('senada-guest-device');
if (!device) {
  device = 'g' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
  store.set('senada-guest-device', device);
}
let me = store.get('senada-guest-name');
let tab = 'now', shownImg = '', lastQ = '', lastLyr = '', lastCur = -99, added = {};

function toast(text) {
  const t = $('toast');
  t.textContent = text;
  t.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove('show'), 2600);
}
function askName() { $('name-in').value = me; $('join').classList.add('show'); setTimeout(() => $('name-in').focus(), 50); }
function saveName() {
  const n = $('name-in').value.replace(/\s+/g, ' ').trim().slice(0, 24);
  if (!n) { $('name-in').focus(); return; }
  me = n;
  store.set('senada-guest-name', me);
  $('me').textContent = me;
  $('join').classList.remove('show');
}
function setTab(t) {
  tab = t;
  ['now', 'add', 'lyrics'].forEach(k => {
    $('tab-' + k).classList.toggle('active', k === t);
    $('v-' + k).classList.toggle('active', k === t);
  });
  if (t === 'add') setTimeout(() => $('q').focus(), 50);
  if (t === 'lyrics') pollLyrics();
}
function paint(s) {
  $('title').textContent = s.hasTrack ? s.name : 'Senada';
  $('artist').textContent = s.hasTrack ? s.artists : 'Nothing playing';
  $('prog').style.width = s.duration ? Math.min(100, 100 * s.position / s.duration) + '%' : '0';
  if (s.image !== shownImg) {
    shownImg = s.image;
    $('art').innerHTML = s.image ? '<img alt="" src="' + esc(s.image) + '">'
      : '<svg viewBox="0 0 24 24"><path d="M12 3v10.55A4 4 0 1 0 14 17V7h4V3h-6z"/></svg>';
    $('bg').style.backgroundImage = s.image ? 'url("' + s.image.replace(/"/g, '') + '")' : 'none';
  }
}
function paintQueue(d) {
  const sig = JSON.stringify(d.queue || []);
  if (sig === lastQ) return;
  lastQ = sig;
  const q = d.queue || [];
  $('queue').innerHTML = q.length ? q.map(t =>
    '<div class="row' + (t.addedBy && t.addedBy === me ? ' mine' : '') + '"><div class="info">' +
      '<div class="t">' + esc(t.name) + '</div>' +
      '<div class="s">' + esc(t.artists) + (t.addedBy ? ' · <span class="by">' + esc(t.addedBy) + '</span>' : '') + '</div>' +
    '</div></div>').join('') : '<div class="empty">Nothing waiting yet. Add a song!</div>';
}
function paintLyrics(d) {
  const sig = d.status + ':' + (d.lines ? d.lines.length : 0) + ':' + (d.lines && d.lines[0] ? d.lines[0].text : '');
  const el = $('lyr-list');
  if (sig !== lastLyr) {
    lastLyr = sig;
    lastCur = -99;
    if (!d.lines || !d.lines.length) {
      el.innerHTML = '<div class="empty">' + (d.status === 'loading' ? 'Loading lyrics…' : 'No lyrics available') + '</div>';
      return;
    }
    el.innerHTML = d.lines.map((l, i) => '<div class="lyr-line" id="ll-' + i + '">' + esc(l.text) +
      (l.sub ? '<div class="lyr-sub">' + esc(l.sub) + '</div>' : '') +
      (l.bg ? '<div class="lyr-bg">' + esc(l.bg) + '</div>' : '') + '</div>').join('');
  }
  if (d.synced && d.current !== lastCur) {
    if (lastCur >= 0) { const old = $('ll-' + lastCur); if (old) old.classList.remove('on'); }
    lastCur = d.current;
    const cur = lastCur >= 0 ? $('ll-' + lastCur) : null;
    if (cur) { cur.classList.add('on'); cur.scrollIntoView({block:'center', behavior:'smooth'}); }
  }
}
function search() {
  const q = $('q').value.trim();
  if (!q) return;
  $('results').innerHTML = '<div class="empty">Searching…</div>';
  fetch(api('/api/search?q=' + encodeURIComponent(q)))
    .then(r => r.json().catch(() => ({})).then(d => r.ok ? d : {tracks: [], error: d.error || 'Could not search. Try again.'}))
    .then(d => {
    if (d.error) { $('results').innerHTML = '<div class="empty">' + esc(d.error) + '</div>'; return; }
    const ts = d.tracks || [];
    $('results').innerHTML = ts.length ? ts.map((t, i) =>
      '<div class="row">' + (t.image ? '<img class="thumb" alt="" src="' + esc(t.image) + '">' : '<div class="thumb"></div>') +
      '<div class="info"><div class="t">' + esc(t.name) + '</div><div class="s">' + esc(t.artists) + '</div></div>' +
      '<button class="add' + (added[t.uri] ? ' done' : '') + '" data-uri="' + esc(t.uri) + '" aria-label="Add to the queue">' +
      (added[t.uri] ? '✓' : '+') + '</button></div>').join('') : '<div class="empty">No songs found.</div>';
  }).catch(() => { $('results').innerHTML = '<div class="empty">Could not search. Try again.</div>'; });
}
$('results').addEventListener('click', e => {
  const b = e.target.closest('.add');
  if (!b || b.classList.contains('done')) return;
  if (!me) { askName(); return; }
  const uri = b.dataset.uri;
  fetch(api('/api/request'), {method: 'POST', headers: {'Content-Type': 'application/json'},
                             body: JSON.stringify({uri: uri, name: me, device: device})})
    .then(r => r.json().then(d => ({ok: r.ok, d: d})))
    .then(({ok, d}) => {
      if (ok) { added[uri] = true; b.classList.add('done'); b.textContent = '✓'; toast('Added to the queue'); pollQueue(); }
      else toast(d.error || 'Could not add the song');
    }).catch(() => toast('Could not reach Senada'));
});
const poll = () => fetch(api('/api/state')).then(r => r.ok ? r.json() : null).then(d => d && paint(d)).catch(() => {});
const pollQueue = () => fetch(api('/api/queue')).then(r => r.ok ? r.json() : null).then(d => d && paintQueue(d)).catch(() => {});
const pollLyrics = () => fetch(api('/api/lyrics')).then(r => r.ok ? r.json() : null).then(d => d && paintLyrics(d)).catch(() => {});
$('me').textContent = me || 'Your name';
if (!me) askName();
poll(); pollQueue();
setInterval(() => { poll(); if (tab === 'now') pollQueue(); if (tab === 'lyrics') pollLyrics(); }, 1500);
</script>
</body>
</html>
"""
