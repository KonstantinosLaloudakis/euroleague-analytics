/* A page as a whole: its real scripts, in the order of its HTML file, run in a vm context with a small stand-in for the document.
   Files come from docs/ unless a test replaces them. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const DOCS = path.join(__dirname, '../../docs');
const SKIP = ['nav.js', 'scroll-hint.js', 'updated-stamp.js'];   // they draw outside the page's own part
const json = f => JSON.parse(fs.readFileSync(path.join(DOCS, 'data', f), 'utf8'));

function element() {
  const parts = new Map();   // '.name' -> element, for the classes written into innerHTML
  const el = {
    innerHTML: '', textContent: '', hidden: false, dataset: {}, clientWidth: 0, attrs: {}, listeners: {},
    style: { setProperty(k, v) { el.style[k] = v; } },
    setAttribute(k, v) { el.attrs[k] = v; }, removeAttribute(k) { delete el.attrs[k]; }, getAttribute: k => (k in el.attrs ? el.attrs[k] : null),
    appendChild(child) { (el.appended || (el.appended = [])).push(child); return child; },
    addEventListener(t, fn) { (el.listeners[t] || (el.listeners[t] = [])).push(fn); },
    classList: {
      names: new Set(),
      add(c) { this.names.add(c); }, remove(c) { this.names.delete(c); }, contains(c) { return this.names.has(c); },
      toggle(c, on) { if (on === undefined ? !this.names.has(c) : on) this.names.add(c); else this.names.delete(c); },
    },
    querySelector(sel) {   // '.name', '#id' or a tag; nothing is found for anything longer
      if (!/^[.#]?[\w-]+$/.test(sel)) return null;
      if (!new RegExp(sel[0] === '.' ? 'class="(?:[^"]* )?' + sel.slice(1) + '[ "]' : sel[0] === '#' ? ' id="' + sel.slice(1) + '"' : '<' + sel + '[ >]').test(el.innerHTML)) return null;
      if (!parts.has(sel)) parts.set(sel, element());
      return parts.get(sel);
    },
    get parentElement() { return el.parent || (el.parent = element()); },
    querySelectorAll: () => [], scrollIntoView(how) { (el.scrolls || (el.scrolls = [])).push(how); }, remove() {}, focus() { el.focused = true; }, blur() { el.focused = false; el.blurred = true; },
  };
  return el;
}

/* Loads `spec.page` at `search` and waits until it stops asking for files. spec = {page, body, title, sub, busy}: the file in docs/
   and the ids of its parts; the page sets .cl-page properties. busy: false for a page that never marks its body as loading.
   spec.skip = scripts of the page that do not load.
   files: path under data/ -> replacement, or null for a failed request. Scripts waiting for DOMContentLoaded are started.
   `global` = the page's window, to call what its scripts define. extra = further properties of that window. */
async function open(spec, search, files = {}, extra = {}) {
  const html = fs.readFileSync(path.join(DOCS, spec.page), 'utf8');
  const scripts = [...html.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m => m[1]).filter(s => !SKIP.includes(s) && !(spec.skip || []).includes(s) && !/^https?:/.test(s));   // outside libraries are not run
  const els = new Map(), asked = [], errors = [], replaced = [];
  const get = id => {   // an element exists once its tag is in the HTML file or in something the page wrote
    if (els.has(id)) return els.get(id);
    const added = [...els.values()].flatMap(e => e.appended || []).find(e => e.id === id);   // made by the page, not written as HTML
    if (added) return added;
    const tag = [html, ...[...els.values()].flatMap(e => [e, ...(e.appended || [])]).map(e => e.innerHTML)].map(h => new RegExp('<[^>]* id="' + id + '"[^>]*>([^<]*)').exec(h)).find(Boolean);
    if (!tag) return null;
    els.set(id, Object.assign(element(), { hidden: / hidden[ >]/.test(tag[0]), textContent: tag[1] }));
    for (const c of (/ class="([^"]*)"/.exec(tag[0]) || ['', ''])[1].split(' ').filter(Boolean)) els.get(id).classList.add(c);
    return els.get(id);
  };
  if (spec.busy !== false) get(spec.body).attrs['aria-busy'] = 'true';
  const page = element(), loaded = [];
  const document = {
    title: '', readyState: 'complete', body: element(), getElementById: get, querySelector: s => (s === '.cl-page' ? page : get(spec.body).querySelector(s)),
    querySelectorAll: () => [], addEventListener: (t, fn) => { if (t === 'DOMContentLoaded') loaded.push(fn); },
    createElement: element, createElementNS: element,   // for the pages that draw SVG
  };
  const sandbox = {
    document, location: { search, hash: '', pathname: '/' + spec.page }, history: { replaceState: (s, t, url) => replaced.push(url) }, URLSearchParams, innerWidth: 1280, addEventListener() {},
    setTimeout: (fn, ms) => setTimeout(fn, ms).unref(),
    setInterval: () => 0, clearInterval() {},
    console: { error: (...a) => errors.push(a), warn() {}, log() {} },
    fetch: async url => {
      const f = url.replace(/^data\//, '');
      asked.push(f);
      if (f in files) return files[f] === null ? { ok: false, status: 404 } : { ok: true, json: async () => files[f] };
      return fs.existsSync(path.join(DOCS, 'data', f)) ? { ok: true, json: async () => json(f) } : { ok: false, status: 404 };
    },
  };
  Object.assign(sandbox, extra);
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  for (const s of scripts) vm.runInContext(fs.readFileSync(path.join(DOCS, s), 'utf8'), sandbox, { filename: s });
  loaded.forEach(fn => fn());
  for (let quiet = 0, n = asked.length; quiet < 5; n = asked.length) {
    await new Promise(r => setImmediate(r));
    quiet = asked.length === n && get(spec.body).attrs['aria-busy'] === undefined ? quiet + 1 : 0;
  }
  const text = id => (get(id) ? get(id).textContent : null);
  return { body: get(spec.body).innerHTML, el: get, title: text(spec.title), sub: text(spec.sub), docTitle: document.title, asked, errors, replaced, global: sandbox };
}

module.exports = { DOCS, json, open };
