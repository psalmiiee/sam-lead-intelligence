/**
 * A small fake DOM for running the app's real page scripts under Node.
 *
 * Deliberately dumb: it implements only what the page scripts actually use.
 * Any id the script asks for that is NOT in the HTML returns null, which is
 * the whole point — a typo'd id then fails loudly here exactly as it would
 * in a browser, instead of being papered over by a permissive mock.
 */

function parseIds(html) {
  const ids = new Set();
  const re = /\bid="([^"]+)"/g;
  let m;
  while ((m = re.exec(html)) !== null) ids.add(m[1]);
  return ids;
}

function parseOptions(html, selectId) {
  // Pulls <option value="..."> out of the <select id="selectId"> block.
  const re = new RegExp(`<select[^>]*id="${selectId}"[^>]*>([\\s\\S]*?)</select>`);
  const block = html.match(re);
  if (!block) return [];
  const opts = [];
  const optRe = /<option value="([^"]*)">([^<]*)<\/option>/g;
  let m;
  while ((m = optRe.exec(block[1])) !== null) {
    opts.push({ value: m[1], text: m[2] });
  }
  return opts;
}

class FakeElement {
  constructor(id, tag = "div") {
    this.id = id;
    this.tagName = tag.toUpperCase();
    this.textContent = "";
    this.innerHTML = "";
    this.value = "";
    this.href = "";
    this.disabled = false;
    this._classes = new Set();
    this._listeners = {};
    this.classList = {
      add: (c) => this._classes.add(c),
      remove: (c) => this._classes.delete(c),
      contains: (c) => this._classes.has(c),
      toggle: (c, force) => {
        const on = force === undefined ? !this._classes.has(c) : Boolean(force);
        if (on) this._classes.add(c);
        else this._classes.delete(c);
        return on;
      },
    };
  }
  addEventListener(type, fn) {
    (this._listeners[type] = this._listeners[type] || []).push(fn);
  }
  async fire(type) {
    const fns = this._listeners[type] || [];
    for (const fn of fns) await fn();
    return fns.length;
  }
  get listenerCount() {
    return Object.values(this._listeners).reduce((n, a) => n + a.length, 0);
  }
}

function createFakeDom(html) {
  const ids = parseIds(html);
  const elements = new Map();

  for (const id of ids) {
    const tag = /Select$/.test(id) ? "select" : /Input$/.test(id) ? "input" : "div";
    elements.set(id, new FakeElement(id, tag));
  }

  const document = {
    getElementById(id) {
      // Returns null for an id absent from the HTML — deliberately strict.
      return elements.has(id) ? elements.get(id) : null;
    },
    createElement(tag) {
      return new FakeElement(null, tag);
    },
    body: {
      appendChild() {},
    },
  };

  return { document, elements, ids };
}

module.exports = { createFakeDom, parseIds, parseOptions, FakeElement };
