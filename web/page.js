const holder = document.querySelector('#app');
const address = document.querySelector('#address');
const state = document.querySelector('#state');
const toast = document.querySelector('#toast');
const site = new URL('.', location.href).href;
const python = new Worker('worker.js', { type: 'module' });
const waiting = new Map();
// These pages were drawn when the site was built, so visitors can read before Python is ready.
const pages = fetch('pages.json').then(reply => reply.json()).catch(() => ({}));
let current = location.hash.slice(1) || '/';
let ready = false;
let count = 0;

// Runs inside the app's own frame. The frame has no origin, so messages are its only way out.
function bridge(anchor) {
  const tell = message => parent.postMessage(message, '*');
  addEventListener('click', event => {
    const link = event.target.closest?.('a[href]');
    if (!link) return;
    const path = link.getAttribute('href');
    if (/^https?:/.test(path)) {
      link.target = '_blank';
      return;
    }
    event.preventDefault();
    tell({ method: 'GET', path });
  });
  addEventListener('submit', event => {
    const form = event.target;
    const fields = new URLSearchParams(new FormData(form, event.submitter)).toString();
    const post = form.getAttribute('method')?.toLowerCase() === 'post';
    const path = form.getAttribute('action') ?? '';
    event.preventDefault();
    tell(post ? { method: 'POST', path, body: fields } : { method: 'GET', path: `${path}?${fields}` });
  });
  for (const name of ['alert', 'confirm', 'prompt', 'print']) {
    window[name] = (text = '') => tell({ popup: name, text: String(text) });
  }
  Object.defineProperty(document, 'domain', { value: '127.0.0.1' });

  // A quick page can finish loading before its frame has a size, and until then there is nothing to scroll.
  const jump = () => document.getElementById(anchor)?.scrollIntoView();
  addEventListener('load', () => (innerHeight ? jump() : addEventListener('resize', jump, { once: true })));
}

function ask(method, path, body) {
  const id = ++count;
  python.postMessage({ id, method, path, body });
  return new Promise((resolve, reject) => waiting.set(id, { resolve, reject }));
}

// The new page loads out of sight and then replaces the old one, so nothing flickers.
function show(html, anchor = '') {
  const script = `<script>(${bridge})(${JSON.stringify(anchor).replaceAll('<', '\\u003c')})</script>`;
  const page = html.replaceAll(/(href|src)="\/static\//g, `$1="${site}static/`);
  const old = [...holder.children];
  const next = document.createElement('iframe');
  next.title = holder.dataset.title;
  next.sandbox = 'allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox';
  next.srcdoc = page.includes('<head>') ? page.replace('<head>', `<head>${script}`) : page + script;
  next.className = 'next';
  next.addEventListener('load', () => {
    old.forEach(frame => frame.remove());
    next.className = '';
  }, { once: true });
  holder.append(next);
}

function save(name, text) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([text]));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function say(title, text) {
  toast.querySelector('strong').textContent = title;
  toast.querySelector('p').textContent = text;
  toast.hidden = false;
}

async function visit(method, target, body = '', remember = true) {
  const url = new URL(target, address.dataset.host + current);
  const path = url.pathname + url.search;
  const anchor = url.hash.slice(1);
  const html = method === 'GET' && !ready && (await pages)[path];
  let reply = { method, path, html };
  if (!html) {
    holder.ariaBusy = 'true';
    if (!ready) state.textContent = state.dataset.wait;
    try {
      reply = await ask(method, path, body);
    } catch (error) {
      return say('That request failed', error);
    } finally {
      holder.ariaBusy = String(waiting.size > 0);
    }
  }
  if (reply.file) return save(reply.file, reply.text);
  toast.hidden = true;
  if (reply.note) say('Demo account', reply.note);
  address.textContent = address.dataset.host + reply.path;
  if (reply.method === 'GET') {
    if (remember && reply.path !== current) history.pushState(null, '', `#${reply.path}`);
    current = reply.path;
  }
  show(reply.html, anchor);
}

addEventListener('message', ({ data, source }) => {
  if (![...holder.children].some(frame => frame.contentWindow === source)) return;
  if (data.popup) say(`${data.popup}() ran${data.text && `: ${data.text}`}`, toast.dataset.popup);
  else visit(data.method, data.path, data.body);
});

addEventListener('popstate', () => visit('GET', location.hash.slice(1) || '/', '', false));
toast.querySelector('button').addEventListener('click', () => { toast.hidden = true; });
document.querySelector('#restart').addEventListener('click', () => {
  history.replaceState(null, '', location.pathname);
  location.reload();
});

python.addEventListener('message', ({ data }) => {
  if (data.id) {
    const { resolve, reject } = waiting.get(data.id);
    waiting.delete(data.id);
    data.error ? reject(data.error) : resolve(data.reply);
  } else if (data.started) {
    ready = state.hidden = true;
    document.documentElement.dataset.ready = '';
  } else {
    state.textContent = `Python could not start in this browser, so you can read but not send anything. ${data.failed}`;
  }
});

python.addEventListener('error', () => {
  state.textContent = 'Python could not be downloaded. Check your connection, then reload the page.';
});

address.textContent = address.dataset.host + current;
visit('GET', current, '', false);
