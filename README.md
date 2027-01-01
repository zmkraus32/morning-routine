# Morning Routine

A morning checklist tied to your goals for the year. Free, with no account.

- **Website:** https://zmkraus32.github.io/morning-routine/
- **Android app:** [download the latest build](https://github.com/zmkraus32/morning-routine/releases/latest)

Pick the steps you want in your morning and check them off each day. Yearly goals fill in from what you log, and a marker climbs the mountain trail as you go. Workouts, Bible reading with notes, books, home projects, sweets and screen time are there if you want them.

Goals can start from a template. The Bible reading plans cover the New Testament and Psalms in a year, or the whole Bible in one year or two, and tell you what to read each day. Each plan can go straight through or by topic. The topics are this app's own arrangement and use every chapter once.

The whole Berean Standard Bible is built in, so you can read each day's chapters without a connection. Its text is in the [public domain](https://berean.bible/licensing.htm). `bible/` is made by `tools/make_bible.py`, and the current copy is the July 31, 2026 revision. The NLT, ESV and NKJV are copyrighted, so the app links to them on bible.com instead of including them.

## Your data

Everything you log stays on your own device, in your browser or in the app. Nothing is sent anywhere, and nobody else can see it. It doesn't sync between devices, and clearing your browser's site data or uninstalling the app erases it. Use **Review > Save a copy of my data** to keep a backup, or to move from the website to the app.

## Feedback

Tap the round button at the top right, then **Send feedback**, to send a message to whoever shared this with you, or [open an issue](https://github.com/zmkraus32/morning-routine/issues) here. Issues are public.

## How it's put together

- `index.html` is the whole interface, for the website and the app.
- `browser.js` saves data in the browser, and `sw.js` lets the site open offline. GitHub Pages serves the site from the `main` branch.
- `android/` is the app. It copies in `index.html` when it's built, saves data in a database on the phone, and adds a wake-up alarm, a morning reminder, automatic screen time and automatic backups to a folder on the phone. It has no internet permission.
- `tools/claude_page.py` makes a single-file version for use as a private Claude artifact.
- `tests/` checks all three in Chrome: `pip install playwright`, then `python tests/run.py`. GitHub runs them on every push and pull request.

Each push that changes the app or the page is built and tested on an Android emulator. Pushes to `main` post a new release, signed with the key in the `SIGNING_KEY` secret. Changing that key would stop updates from installing over the current app.

## Fonts

Figtree and Jost, used under the SIL Open Font License. See `licenses/`.
