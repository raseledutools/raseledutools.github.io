// ==UserScript==
// @name         Alap All Contacts + Call
// @namespace    https://raseledutools.github.io/
// @version      1.0.0
// @description  Alap Web এ সব contact এক জায়গায় দেখায় এবং এক ক্লিকে call দেয়
// @match        https://web.alaap.gov.bd/*
// @grant        GM_getValue
// @grant        GM_setValue
// @run-at       document-idle
// @updateURL    https://raseledutools.github.io/alap-contacts.user.js
// @downloadURL  https://raseledutools.github.io/alap-contacts.user.js
// ==/UserScript==

(function () {
  'use strict';
  if (window.top !== window.self || document.getElementById('alapx-host')) return;

  /* ---------- storage ---------- */
  const store = {
    get(k, d) {
      try { if (typeof GM_getValue === 'function') return GM_getValue(k, d); } catch (e) {}
      try { const v = localStorage.getItem('alapx_' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; }
    },
    set(k, v) {
      try { if (typeof GM_setValue === 'function') return GM_setValue(k, v); } catch (e) {}
      try { localStorage.setItem('alapx_' + k, JSON.stringify(v)); } catch (e) {}
    }
  };

  /* ---------- helpers ---------- */
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const visible = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  const q = sel => { try { return sel ? document.querySelector(sel) : null; } catch (e) { return null; } };
  const clsOf = el => (el.className && el.className.baseVal !== undefined) ? el.className.baseVal : (el.className || '');
  const sig = el => ((el.id || '') + ' ' + clsOf(el) + ' ' + (el.title || '') + ' ' + (el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('name') || '')).toLowerCase();

  const PHONE_RE = /(?:\+?88)?0?1[3-9]\d{8}/;

  function normalize(num) {
    let d = String(num).replace(/[^\d]/g, '');
    if (/^8801[3-9]\d{8}$/.test(d)) return d;
    if (/^01[3-9]\d{8}$/.test(d)) return '88' + d;
    if (/^1[3-9]\d{8}$/.test(d)) return '880' + d;
    return d;
  }
  function format(num, mode) {
    const n = normalize(num);
    if (!/^8801[3-9]\d{8}$/.test(n)) return n;
    if (mode === 'local') return '0' + n.slice(3);
    if (mode === 'plus') return '+' + n;
    return n;
  }

  /* ---------- contacts ---------- */
  function parseImport(text) {
    const out = [];
    if (/BEGIN:VCARD/i.test(text)) {
      text.split(/BEGIN:VCARD/i).slice(1).forEach(card => {
        const fn = (card.match(/^FN[^:]*:(.+)$/im) || [])[1];
        const tels = [...card.matchAll(/^TEL[^:]*:(.+)$/gim)].map(m => m[1].trim());
        tels.forEach(t => out.push({ name: (fn || t).trim(), number: normalize(t) }));
      });
      return out;
    }
    text.split(/\r?\n/).forEach(line => {
      line = line.trim();
      if (!line) return;
      const m = line.match(/\+?\d[\d\s-]{6,}\d/);
      if (!m) return;
      const name = line.replace(m[0], '').replace(/[,;"\t]+/g, ' ').replace(/\s+/g, ' ').trim();
      out.push({ name: name || m[0].trim(), number: normalize(m[0]) });
    });
    return out;
  }

  function scanPage() {
    const found = [];
    document.querySelectorAll('li,tr,.media,.list-group-item,[class*=contact],[class*=buddy]').forEach(el => {
      if (el.closest('#alapx-host')) return;
      if (el.querySelector('li,tr')) return;
      const t = (el.innerText || el.textContent || '').trim();
      if (!t || t.length > 200) return;
      const m = t.match(PHONE_RE);
      if (!m) return;
      const name = t.replace(m[0], '').split('\n').map(s => s.trim()).filter(Boolean)[0] || m[0];
      found.push({ name, number: normalize(m[0]) });
    });
    return found;
  }

  function allContacts() {
    const map = new Map();
    [...store.get('imported', []), ...scanPage()].forEach(c => {
      if (!c.number) return;
      const old = map.get(c.number);
      if (!old || (old.name === old.number && c.name !== c.number)) map.set(c.number, c);
    });
    return [...map.values()].sort((a, b) => a.name.localeCompare(b.name, 'bn'));
  }

  /* ---------- dialing ---------- */
  function openDialer() {
    const el = [...document.querySelectorAll('a,li,span,button,div')]
      .find(e => visible(e) && e.children.length <= 2 && /^\s*dialer\s*$/i.test(e.textContent || ''));
    if (el) el.click();
  }

  function findDialInput() {
    const c = q(store.get('selInput', ''));
    if (c && visible(c)) return c;
    const boxes = [...document.querySelectorAll('.modal,[role=dialog],[class*=dial]')].filter(visible);
    for (const m of boxes) {
      if (!/dial/i.test(sig(m) + ' ' + (m.textContent || '').slice(0, 300))) continue;
      const i = [...m.querySelectorAll('input')].find(x => visible(x) && !/password|hidden|checkbox|radio|file/.test(x.type));
      if (i) return i;
    }
    return [...document.querySelectorAll('input')].find(x => visible(x) && !/password|hidden|checkbox|radio|file/.test(x.type) && /dial|number|phone|mobile/.test(sig(x) + ' ' + (x.placeholder || '').toLowerCase()));
  }

  function findCallBtn(inp) {
    const c = q(store.get('selCall', ''));
    if (c && visible(c)) return c;
    let root = inp.closest('.modal,[role=dialog]') || inp.parentElement;
    for (let i = 0; i < 3 && root.parentElement && !root.querySelector('button,a'); i++) root = root.parentElement;
    const ok = b => visible(b) && /call|dial|phone/.test(sig(b)) && !/hang|end|cancel|close|back|clear|delete/.test(sig(b));
    return [...root.querySelectorAll('button,a')].find(ok) || [...root.querySelectorAll('div,span,i')].find(ok);
  }

  function setValue(inp, v) {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    inp.focus();
    setter.call(inp, '');
    inp.dispatchEvent(new Event('input', { bubbles: true }));
    setter.call(inp, v);
    ['input', 'change', 'keyup'].forEach(t => inp.dispatchEvent(new Event(t, { bubbles: true })));
  }

  async function callNumber(num) {
    const mode = store.get('fmt', 'intl');
    const dial = format(num, mode);
    let inp = findDialInput();
    if (!inp) {
      openDialer();
      for (let i = 0; i < 12 && !inp; i++) { await sleep(300); inp = findDialInput(); }
    }
    if (!inp) { toast('Dialer এর number box পাওয়া যায়নি। ⚙ → "Number box দেখান" চাপুন।'); return; }
    setValue(inp, dial);
    if (!store.get('autoCall', true)) { toast('Number বসানো হয়েছে: ' + dial); hidePanel(); return; }
    await sleep(300);
    const btn = findCallBtn(inp);
    if (!btn) { toast('Call button পাওয়া যায়নি। ⚙ → "Call button দেখান" চাপুন।'); return; }
    hidePanel();
    btn.click();
  }

  /* ---------- selector picker ---------- */
  function cssPath(el) {
    if (el.id && document.querySelectorAll('#' + CSS.escape(el.id)).length === 1) return '#' + CSS.escape(el.id);
    const parts = [];
    while (el && el.nodeType === 1 && el !== document.body) {
      let s = el.tagName.toLowerCase();
      if (el.id && document.querySelectorAll('#' + CSS.escape(el.id)).length === 1) { parts.unshift('#' + CSS.escape(el.id)); break; }
      const p = el.parentElement;
      if (p) {
        const sib = [...p.children].filter(c => c.tagName === el.tagName);
        if (sib.length > 1) s += ':nth-of-type(' + (sib.indexOf(el) + 1) + ')';
      }
      parts.unshift(s);
      el = p;
    }
    return parts.join('>');
  }

  function pick(key, label) {
    hidePanel();
    toast(label + ' এর উপর এখন click করুন (Dialer খোলা থাকতে হবে)', 8000);
    const handler = e => {
      e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
      document.removeEventListener('click', handler, true);
      store.set(key, cssPath(e.target));
      toast('সংরক্ষিত হয়েছে ✔');
      showPanel(true);
    };
    document.addEventListener('click', handler, true);
  }

  /* ---------- UI (shadow DOM) ---------- */
  const host = document.createElement('div');
  host.id = 'alapx-host';
  host.style.cssText = 'position:fixed;z-index:2147483647;right:0;bottom:0;';
  const root = host.attachShadow({ mode: 'open' });
  root.innerHTML = `
  <style>
    *{box-sizing:border-box;font-family:system-ui,-apple-system,"Noto Sans Bengali",sans-serif}
    .fab{position:fixed;right:16px;bottom:16px;border:0;border-radius:50px;padding:12px 18px;font-size:15px;font-weight:700;color:#fff;
      background:linear-gradient(90deg,#7c3aed,#db2777);box-shadow:0 6px 18px rgba(0,0,0,.35);cursor:pointer}
    .panel{position:fixed;right:16px;bottom:70px;width:min(380px,calc(100vw - 32px));max-height:min(560px,calc(100vh - 100px));
      display:none;flex-direction:column;background:#fff;color:#111;border-radius:16px;box-shadow:0 12px 40px rgba(0,0,0,.4);overflow:hidden}
    .panel.open{display:flex}
    header{display:flex;align-items:center;justify-content:space-between;padding:12px 14px;background:linear-gradient(90deg,#7c3aed,#db2777);color:#fff;font-weight:700}
    header button{background:none;border:0;color:#fff;font-size:20px;cursor:pointer}
    .bar{display:flex;gap:6px;padding:8px;border-bottom:1px solid #eee}
    .bar input{flex:1;min-width:0;padding:8px 10px;border:1px solid #ccc;border-radius:8px;font-size:14px}
    .bar button,.btn{padding:7px 10px;border:1px solid #ccc;background:#f5f5f5;border-radius:8px;cursor:pointer;font-size:13px}
    .list{overflow:auto;flex:1}
    .row{display:flex;align-items:center;gap:8px;padding:9px 12px;border-bottom:1px solid #f0f0f0}
    .info{flex:1;min-width:0}
    .name{font-weight:600;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .num{font-size:12px;color:#666}
    .call{border:0;border-radius:50%;width:38px;height:38px;background:#16a34a;color:#fff;font-size:17px;cursor:pointer;flex:none}
    .sub{display:none;padding:10px;border-bottom:1px solid #eee;background:#fafafa;font-size:13px}
    .sub.open{display:block}
    .sub textarea{width:100%;height:110px;margin:6px 0;padding:6px;border:1px solid #ccc;border-radius:8px;font-size:13px}
    .sub label{display:block;margin:6px 0}
    .sub .btn{margin:3px 3px 0 0}
    .empty{padding:20px;text-align:center;color:#777;font-size:13px;line-height:1.6}
    .toast{position:fixed;left:50%;bottom:90px;transform:translateX(-50%);background:#222;color:#fff;padding:10px 16px;border-radius:10px;font-size:14px;display:none;max-width:90vw}
  </style>
  <button class="fab" id="fab">📞 Contacts</button>
  <div class="panel" id="panel">
    <header><span>Alap — All Contacts <small id="cnt"></small></span><button id="x">×</button></header>
    <div class="bar">
      <input id="s" placeholder="নাম বা নম্বর খুঁজুন">
      <button id="scan" title="Rescan">⟳</button>
      <button id="imp" title="Import">＋</button>
      <button id="set" title="Settings">⚙</button>
    </div>
    <div class="sub" id="impBox">
      সব নম্বর paste করুন (প্রতি লাইনে <b>নাম, নম্বর</b>) অথবা .vcf/.csv file বেছে নিন।
      <textarea id="ta" placeholder="Rahim, 01712345678&#10;Karim, 01812345678"></textarea>
      <input type="file" id="file" accept=".vcf,.csv,.txt">
      <div><button class="btn" id="impSave">Save</button><button class="btn" id="impClear">সব imported মুছুন</button></div>
    </div>
    <div class="sub" id="setBox">
      <label>Number format:
        <select id="fmt"><option value="intl">8801XXXXXXXXX</option><option value="local">01XXXXXXXXX</option><option value="plus">+8801XXXXXXXXX</option></select>
      </label>
      <label><input type="checkbox" id="auto"> নম্বর বসিয়ে নিজে Call button চাপো</label>
      <div>Auto-detect কাজ না করলে (Dialer খুলে):</div>
      <button class="btn" id="pIn">Number box দেখান</button>
      <button class="btn" id="pCall">Call button দেখান</button>
      <button class="btn" id="pReset">Reset</button>
    </div>
    <div class="list" id="list"></div>
  </div>
  <div class="toast" id="toast"></div>`;
  document.documentElement.appendChild(host);

  const $ = id => root.getElementById(id);
  let toastTimer;
  function toast(msg, ms = 4000) {
    const t = $('toast'); t.textContent = msg; t.style.display = 'block';
    clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.style.display = 'none'), ms);
  }
  function hidePanel() { $('panel').classList.remove('open'); }
  function showPanel(refresh) { $('panel').classList.add('open'); if (refresh) render(); }

  function render() {
    const term = $('s').value.trim().toLowerCase();
    const all = allContacts();
    const list = all.filter(c => !term || c.name.toLowerCase().includes(term) || c.number.includes(term.replace(/[^\d]/g, '') || '\u0000'));
    $('cnt').textContent = '(' + all.length + ')';
    const box = $('list');
    box.textContent = '';
    if (!list.length) {
      const d = document.createElement('div');
      d.className = 'empty';
      d.textContent = all.length ? 'কিছু পাওয়া যায়নি।' : 'কোনো contact নেই। ＋ চেপে আপনার নম্বরগুলো import করুন, অথবা Alap এর Contact ট্যাব খুলে ⟳ চাপুন।';
      box.appendChild(d);
      return;
    }
    list.forEach(c => {
      const r = document.createElement('div'); r.className = 'row';
      const i = document.createElement('div'); i.className = 'info';
      const n = document.createElement('div'); n.className = 'name'; n.textContent = c.name;
      const m = document.createElement('div'); m.className = 'num'; m.textContent = c.number;
      i.append(n, m);
      const b = document.createElement('button'); b.className = 'call'; b.textContent = '📞'; b.title = 'Call ' + c.name;
      b.addEventListener('click', () => callNumber(c.number));
      r.append(i, b); box.appendChild(r);
    });
  }

  $('fab').addEventListener('click', () => ($('panel').classList.contains('open') ? hidePanel() : showPanel(true)));
  $('x').addEventListener('click', hidePanel);
  $('s').addEventListener('input', render);
  $('scan').addEventListener('click', () => { render(); toast('Rescan হয়েছে'); });
  $('imp').addEventListener('click', () => { $('setBox').classList.remove('open'); $('impBox').classList.toggle('open'); });
  $('set').addEventListener('click', () => { $('impBox').classList.remove('open'); $('setBox').classList.toggle('open'); });
  $('file').addEventListener('change', e => {
    const f = e.target.files[0]; if (!f) return;
    const r = new FileReader(); r.onload = () => { $('ta').value = r.result; }; r.readAsText(f);
  });
  $('impSave').addEventListener('click', () => {
    const add = parseImport($('ta').value);
    const map = new Map(store.get('imported', []).map(c => [c.number, c]));
    add.forEach(c => map.set(c.number, c));
    store.set('imported', [...map.values()]);
    $('ta').value = ''; $('impBox').classList.remove('open');
    render(); toast(add.length + ' টি contact যোগ হয়েছে');
  });
  $('impClear').addEventListener('click', () => {
    if (confirm('Imported সব contact মুছে ফেলবেন?')) { store.set('imported', []); render(); }
  });
  $('fmt').value = store.get('fmt', 'intl');
  $('fmt').addEventListener('change', e => store.set('fmt', e.target.value));
  $('auto').checked = store.get('autoCall', true);
  $('auto').addEventListener('change', e => store.set('autoCall', e.target.checked));
  $('pIn').addEventListener('click', () => pick('selInput', 'Dialer এর number box'));
  $('pCall').addEventListener('click', () => pick('selCall', 'সবুজ Call button'));
  $('pReset').addEventListener('click', () => { store.set('selInput', ''); store.set('selCall', ''); toast('Reset হয়েছে'); });

  render();
})();
