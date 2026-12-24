// Fast AI: নিজের Gemini key দিলে সরাসরি Gemini, না দিলে Firebase AI Logic।
// repo তে কোনো key থাকে না। deploy এর সময় GEMINI_API_KEY secret নিচের placeholder এ বসে
// (তখন key টা live site এর JS এ সবাই দেখতে পারে)। নিজের key দিলে সেটাই আগে ব্যবহার হয়।
const RECAPTCHA_SITE_KEY = ''; // App Check এর reCAPTCHA Enterprise site key এখানে বসবে
const MODEL = 'gemini-3.5-flash-lite';
const SDK = 'https://www.gstatic.com/firebasejs/13.4.0/';

const $ = id => document.getElementById(id);
const modal = $('fastAiModal'), log = $('fastAiLog'), input = $('fastAiInput'), send = $('fastAiSend');
let modelPromise, busy = false, files = [];
const history = [];
const KEY = 'fastAiKey';
const MAX_BYTES = 10 * 1024 * 1024;
const SITE_KEY = '__GEMINI_API_KEY__';
const ownKey = () => { try { return localStorage.getItem(KEY) || ''; } catch { return ''; } };
const getKey = () => ownKey() || (SITE_KEY.startsWith('__') ? '' : SITE_KEY);

const toggle = open => {
  modal.classList.toggle('active', open);
  if (open) setTimeout(() => input.focus(), 300);
};
const add = (cls, text) => {
  const el = document.createElement('div');
  el.className = 'fa-msg ' + cls;
  el.textContent = text;
  log.appendChild(el);
  log.scrollTop = log.scrollHeight;
  return el;
};

async function createModel() {
  const [{ initializeApp }, check, ai] = await Promise.all(
    ['app', 'app-check', 'ai'].map(n => import(`${SDK}firebase-${n}.js`))
  );
  const app = initializeApp({
    apiKey: 'AIzaSyDGd3KAo45UuqmeGFALziz_oKm3htEASHY',
    authDomain: 'mywebtools-f8d53.firebaseapp.com',
    projectId: 'mywebtools-f8d53',
    appId: '1:979594414301:web:7048c995e56e331a85f334'
  }, 'fast-ai');
  check.initializeAppCheck(app, {
    provider: new check.ReCaptchaEnterpriseProvider(RECAPTCHA_SITE_KEY),
    isTokenAutoRefreshEnabled: true
  });
  const service = ai.getAI(app, { backend: new ai.GoogleAIBackend() });
  return ai.getGenerativeModel(service, { model: MODEL });
}

async function generate(contents) {
  const key = getKey();
  if (!key) {
    modelPromise ||= createModel();
    const result = await (await modelPromise).generateContent({ contents });
    return result.response.text();
  }
  const res = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${MODEL}:generateContent`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
    body: JSON.stringify({ contents })
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error?.message || res.status);
  return (data.candidates?.[0]?.content?.parts || []).map(p => p.text || '').join('');
}

const toPart = file => new Promise((resolve, reject) => {
  const type = file.type.startsWith('image/') || file.type === 'application/pdf' ? file.type : 'text/plain';
  const reader = new FileReader();
  reader.onload = () => resolve({ inlineData: { mimeType: type, data: reader.result.split(',')[1] || '' } });
  reader.onerror = () => reject(new Error(file.name + ' পড়া গেল না'));
  reader.readAsDataURL(file);
});

function showFiles() {
  $('fastAiFiles').replaceChildren(...files.map((f, i) => {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.textContent = f.name + ' ✕';
    chip.onclick = () => { files.splice(i, 1); showFiles(); };
    return chip;
  }));
}

function addFiles(list) {
  for (const f of list) {
    if (files.reduce((n, x) => n + x.size, f.size) > MAX_BYTES) {
      add('fa-bot', f.name + ' যোগ হয়নি: মোট ১০ MB এর বেশি।');
      continue;
    }
    files.push(f);
  }
  showFiles();
}

async function ask() {
  const q = input.value.trim();
  if ((!q && !files.length) || busy) return;
  if (!getKey() && !RECAPTCHA_SITE_KEY) {
    add('fa-bot', 'উপরে নিজের Gemini API key দিন।');
    $('fastAiKeyBox').open = true;
    return;
  }
  busy = true; send.disabled = true; input.value = '';
  const sent = files;
  files = []; showFiles();
  add('fa-user', [q, ...sent.map(f => '📎 ' + f.name)].filter(Boolean).join('\n'));
  const reply = add('fa-bot', '...');
  try {
    const parts = await Promise.all(sent.map(toPart));
    if (q) parts.push({ text: q });
    const turn = { role: 'user', parts };
    // পুরনো কথা বাদ দিয়ে request ছোট রাখা
    while (history.length && JSON.stringify([...history, turn]).length > 15e6) history.splice(0, 2);
    const text = await generate([...history, turn]);
    if (!text) throw new Error('কোনো উত্তর আসেনি');
    reply.textContent = text;
    history.push(turn, { role: 'model', parts: [{ text }] });
  } catch (e) {
    console.error(e);
    reply.textContent = 'সমস্যা হয়েছে: ' + e.message;
    input.value = q;
    files = sent.concat(files); showFiles();
  }
  busy = false; send.disabled = false;
  log.scrollTop = log.scrollHeight;
}

const keyState = () => { $('fastAiKeyState').textContent = ownKey() ? 'এই browser এ key save করা আছে।' : getKey() ? 'site এর key ব্যবহার হচ্ছে।' : 'key save করা নেই।'; };
$('fastAiKeySave').addEventListener('click', () => {
  const v = $('fastAiKey').value.trim();
  if (!v) return;
  try { localStorage.setItem(KEY, v); } catch { return add('fa-bot', 'এই browser key save করতে দিচ্ছে না।'); }
  $('fastAiKey').value = '';
  $('fastAiKeyBox').open = false;
  keyState();
});
$('fastAiKeyClear').addEventListener('click', () => { try { localStorage.removeItem(KEY); } catch {} keyState(); });
keyState();

$('fastAiAttach').addEventListener('click', () => $('fastAiFile').click());
$('fastAiFile').addEventListener('change', e => { addFiles(e.target.files); e.target.value = ''; });
input.addEventListener('paste', e => { if (e.clipboardData.files.length) { e.preventDefault(); addFiles(e.clipboardData.files); } });

$('fastAiOpen').addEventListener('click', () => toggle(true));
$('fastAiClose').addEventListener('click', () => toggle(false));
modal.addEventListener('click', e => { if (e.target === modal) toggle(false); });
send.addEventListener('click', ask);
const grow = () => { input.style.height = 'auto'; input.style.height = input.scrollHeight + 'px'; };
input.addEventListener('input', grow);
send.addEventListener('click', grow);
// phone এ Enter নতুন লাইন, desktop এ Enter পাঠায় (Shift+Enter নতুন লাইন)
input.addEventListener('keydown', e => {
  if (e.key !== 'Enter' || e.shiftKey || e.isComposing || matchMedia('(pointer: coarse)').matches) return;
  e.preventDefault();
  ask();
  grow();
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') toggle(false); });
