// Fast AI: Firebase AI Logic দিয়ে Gemini। Gemini key এই repo তে থাকে না, Firebase এর কাছে থাকে।
// নিচের দুইটা মান public, secret নয়।
const RECAPTCHA_SITE_KEY = ''; // App Check এর reCAPTCHA Enterprise site key এখানে বসবে
const MODEL = 'gemini-3.5-flash-lite';
const SDK = 'https://www.gstatic.com/firebasejs/13.4.0/';

const $ = id => document.getElementById(id);
const modal = $('fastAiModal'), log = $('fastAiLog'), input = $('fastAiInput'), send = $('fastAiSend');
let chatPromise, busy = false;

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

async function createChat() {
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
  return ai.getGenerativeModel(service, { model: MODEL }).startChat();
}

async function ask() {
  const q = input.value.trim();
  if (!q || busy) return;
  if (!RECAPTCHA_SITE_KEY) {
    add('fa-bot', 'Fast AI এর setup এখনো বাকি আছে।');
    return;
  }
  busy = true; send.disabled = true; input.value = '';
  add('fa-user', q);
  const reply = add('fa-bot', '...');
  try {
    chatPromise ||= createChat();
    const chat = await chatPromise;
    const result = await chat.sendMessage(q);
    reply.textContent = result.response.text() || 'কোনো উত্তর আসেনি';
  } catch (e) {
    console.error(e);
    reply.textContent = 'সমস্যা হয়েছে: ' + e.message;
    input.value = q;
  }
  busy = false; send.disabled = false;
  log.scrollTop = log.scrollHeight;
}

$('fastAiOpen').addEventListener('click', () => toggle(true));
$('fastAiClose').addEventListener('click', () => toggle(false));
modal.addEventListener('click', e => { if (e.target === modal) toggle(false); });
send.addEventListener('click', ask);
input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing) ask(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') toggle(false); });
