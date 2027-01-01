// Gives the shared site the storage the page expects, kept in this browser only.
(() => {
  // Other sites on the same github.io address share this storage, so every key is marked.
  const MARK = 'morning-routine/';
  let store;
  try { store = window.localStorage; store.getItem(MARK); } catch { return; }
  const read = path => { try { return JSON.parse(store.getItem(MARK + path)); } catch { return null; } };
  const paths = () => Object.keys(store).filter(k => k.startsWith(MARK)).map(k => k.slice(MARK.length));
  const collectionOf = path => path.slice(0, path.indexOf('/'));
  // Use the chosen colors from the first moment, so the page doesn't flash.
  const chosen = read('settings/view')?.theme;
  if (chosen) document.documentElement.dataset.theme = chosen;
  const listeners = [];
  const snapshot = name => ({
    docs: paths().filter(p => collectionOf(p) === name).sort()
      .map(p => [p, read(p)]).filter(([, data]) => data)
      .map(([p, data]) => ({ id: p.slice(name.length + 1), exists: true, data: () => data })),
    metadata: { fromCache: false, hasPendingWrites: false },
  });
  const changed = name => listeners.filter(l => l.name === name).forEach(l => l.next(snapshot(name)));
  const write = (path, data) => {
    try { store.setItem(MARK + path, JSON.stringify(data)); } catch { throw { code: 'quota_exceeded' }; }
  };

  const db = {
    doc: path => ({
      set: async data => { write(path, data); changed(collectionOf(path)); },
      delete: async () => { store.removeItem(MARK + path); changed(collectionOf(path)); },
    }),
    collection: name => ({
      onSnapshot: next => { listeners.push({ name, next }); setTimeout(() => next(snapshot(name))); },
    }),
  };

  // Keep two open tabs in step.
  addEventListener('storage', e => {
    if (e.key === null) new Set(listeners.map(l => l.name)).forEach(changed);
    else if (e.key.startsWith(MARK)) changed(collectionOf(e.key.slice(MARK.length)));
  });

  const save = async ({ filename, data }) => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([data], { type: 'application/json' }));
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  };

  window.claude = { use: async name => name === 'db' ? db : name === 'downloads' ? { save } : null };
  window.webApp = {
    // The site always loads its newest version, so the date it changed says which one this is.
    about() {
      const changed = new Date(document.lastModified).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
      const agent = navigator.userAgent;
      const device = /iPhone|iPad/.test(agent) ? 'iPhone or iPad' : /Android/.test(agent) ? 'Android' : 'computer';
      return `website from ${changed}, ${device}`;
    },
    async share(text) {
      if (navigator.share) { await navigator.share({ text }); return 'shared'; }
      await navigator.clipboard.writeText(text);
      return 'copied';
    },
    onBackup: null, // the page sets this to receive the text of the chosen file
    pickBackup() {
      const input = document.createElement('input');
      input.type = 'file';
      input.accept = '.json,application/json';
      input.onchange = async () => { if (input.files[0]) this.onBackup?.(await input.files[0].text()); };
      input.click();
    },
    // Swaps everything for the saved copy, and puts the old data back if it doesn't fit.
    replaceAll(all) {
      const before = paths().map(p => [p, store.getItem(MARK + p)]);
      const clear = () => paths().forEach(p => store.removeItem(MARK + p));
      try {
        clear();
        for (const [path, data] of Object.entries(all)) write(path, data);
        return true;
      } catch {
        clear();
        before.forEach(([p, text]) => store.setItem(MARK + p, text));
        return false;
      }
    },
  };

  navigator.storage?.persist?.().catch(() => {});
  if ('serviceWorker' in navigator && location.protocol === 'https:') {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
})();
