package com.zeph.goaltracker

import android.os.Build
import android.webkit.JavascriptInterface
import java.time.LocalDate
import org.json.JSONException
import org.json.JSONObject

/** What the page can ask the phone to do. Called from native.js, off the main thread. */
class Native(private val activity: MainActivity, private val store: Store) {
    @JavascriptInterface
    fun loadAll(): String = store.loadAll()

    @JavascriptInterface
    fun put(path: String, body: String): Boolean = store.put(path, body)

    @JavascriptInterface
    fun remove(path: String): Boolean = store.remove(path)

    @JavascriptInterface
    fun replaceAll(all: String): Boolean = try {
        store.replaceAll(JSONObject(all))
    } catch (e: JSONException) {
        false
    }

    @JavascriptInterface
    fun screenMinutes(day: Int): Int = ScreenTime.minutes(activity, LocalDate.ofEpochDay(day.toLong()))

    @JavascriptInterface
    fun state(): String {
        val reminder = Reminders.setting(activity)
        val backup = Backups.status(activity)
        val app = activity.packageManager.getPackageInfo(activity.packageName, 0)
        return JSONObject()
            .put("reminder", reminder.on)
            .put("minutes", reminder.minutes)
            .put("weekdays", reminder.weekdaysOnly)
            .put("follow", reminder.followAlarm)
            .put("nextAlarm", Reminders.nextAlarm(activity) ?: 0)
            .put("alarmMinutes", activity.alarmChoice().first)
            .put("alarmWeekdays", activity.alarmChoice().second)
            .put("backupOn", backup.on)
            .put("backupAt", backup.at)
            .put("backupFailed", backup.failed)
            .put("version", app.versionName)
            .put("about", "${app.versionName}, Android ${Build.VERSION.RELEASE}, ${Build.MODEL}")
            .put("installedAt", app.lastUpdateTime)
            .put("askedAt", activity.getSharedPreferences("updates", 0).getLong("askedAt", 0))
            .put("canNotify", Reminders.canNotify(activity))
            .put("screenTime", ScreenTime.allowed(activity))
            .toString()
    }

    @JavascriptInterface
    fun setReminder(on: Boolean, minutes: Int, weekdaysOnly: Boolean, followAlarm: Boolean) {
        Reminders.save(
            activity, Reminders.Setting(on, minutes.coerceIn(0, 1439), weekdaysOnly, followAlarm),
        )
        if (on) activity.runOnUiThread { activity.askToNotify() }
    }

    @JavascriptInterface
    fun setAlarm(minutes: Int, weekdaysOnly: Boolean) =
        activity.runOnUiThread { activity.setAlarm(minutes.coerceIn(0, 1439), weekdaysOnly) }

    @JavascriptInterface
    fun share(text: String) = activity.runOnUiThread { activity.share(text) }

    /** Opens the download page in the browser. The app itself never goes online. */
    @JavascriptInterface
    fun openDownloads() = activity.runOnUiThread { activity.openDownloads() }

    /** Matches the screen's edges to the chosen colors: "light", "dark", or empty to follow the phone. */
    @JavascriptInterface
    fun setTheme(theme: String) {
        activity.getSharedPreferences("look", 0).edit().putString("theme", theme).apply()
        activity.runOnUiThread { activity.applyTheme(theme) }
    }

    /** Opens a chapter in another translation, in the Bible app or the browser. */
    @JavascriptInterface
    fun openBible(version: Int, passage: String) {
        if (Regex("[1-3A-Z]{3}\\.\\d{1,3}\\.[A-Z]{3,4}").matches(passage)) {
            activity.runOnUiThread { activity.openPage("https://www.bible.com/bible/$version/$passage") }
        }
    }

    /** Waits another two weeks before suggesting an update. */
    @JavascriptInterface
    fun askLater() = activity.getSharedPreferences("updates", 0).edit()
        .putLong("askedAt", System.currentTimeMillis()).apply()

    @JavascriptInterface
    fun chooseBackupFolder() = activity.runOnUiThread { activity.chooseBackupFolder() }

    @JavascriptInterface
    fun stopBackups() = Backups.stop(activity)

    @JavascriptInterface
    fun openUsageAccess() = activity.runOnUiThread { activity.openUsageAccess() }

    @JavascriptInterface
    fun openNotifications() = activity.runOnUiThread { activity.openNotifications() }

    @JavascriptInterface
    fun saveFile(name: String, text: String) = activity.runOnUiThread { activity.saveFile(name, text) }

    @JavascriptInterface
    fun pickBackup() = activity.runOnUiThread { activity.pickBackup() }
}
