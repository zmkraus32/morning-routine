// Gives the page the same storage it uses on the web, kept in a database on this phone.
(() => {
  const phone = window.Native;
  if (!phone) return;
  const docs = new Map(Object.entries(JSON.parse(phone.loadAll())));
  const chosen = docs.get('settings/view')?.theme;
  if (chosen) document.documentElement.dataset.theme = chosen;
  const listeners = [];
  const collectionOf = path => path.slice(0, path.indexOf('/'));
  const snapshot = name => ({
    docs: [...docs]
      .filter(([path]) => collectionOf(path) === name)
      .map(([path, data]) => ({ id: path.slice(name.length + 1), exists: true, data: () => data })),
    metadata: { fromCache: false, hasPendingWrites: false },
  });
  const changed = path => listeners
    .filter(l => l.name === collectionOf(path))
    .forEach(l => l.next(snapshot(l.name)));
  const check = ok => { if (!ok) throw { code: 'unavailable', message: 'The phone could not save this.' }; };

  const db = {
    doc: path => ({
      set: async data => {
        const text = JSON.stringify(data);
        check(phone.put(path, text));
        docs.set(path, JSON.parse(text));
        changed(path);
      },
      delete: async () => {
        check(phone.remove(path));
        docs.delete(path);
        changed(path);
      },
    }),
    collection: name => ({
      onSnapshot: next => {
        const listener = { name, next };
        listeners.push(listener);
        setTimeout(() => next(snapshot(name)));
        return () => listeners.splice(listeners.indexOf(listener), 1);
      },
    }),
  };

  window.claude = {
    use: async name => name === 'db' ? db
      : name === 'downloads' ? { save: async ({ filename, data }) => phone.saveFile(filename, data) }
      : null,
  };

  window.nativeApp = {
    state: () => JSON.parse(phone.state()),
    // Minutes on the phone that day, or null if it isn't known.
    screenMinutes: day => { const n = phone.screenMinutes(day); return n < 0 ? null : n; },
    setReminder: (on, minutes, weekdays, follow) => phone.setReminder(on, minutes, weekdays, follow),
    setAlarm: (minutes, weekdays) => phone.setAlarm(minutes, weekdays),
    chooseBackupFolder: () => phone.chooseBackupFolder(),
    stopBackups: () => phone.stopBackups(),
    openUsageAccess: () => phone.openUsageAccess(),
    openNotifications: () => phone.openNotifications(),
    pickBackup: () => phone.pickBackup(),
    about: () => JSON.parse(phone.state()).about,
    share: async text => phone.share(text),
    openDownloads: () => phone.openDownloads(),
    openBible: (version, passage) => phone.openBible(version, passage),
    setTheme: theme => phone.setTheme(theme),
    askLater: () => phone.askLater(),
    replaceAll: all => phone.replaceAll(JSON.stringify(all)),
    onBackup: null, // the page sets this to receive the text of the chosen file
  };
})();
