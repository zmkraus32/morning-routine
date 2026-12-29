package com.zeph.goaltracker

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
        return JSONObject()
            .put("reminder", reminder.on)
            .put("minutes", reminder.minutes)
            .put("weekdays", reminder.weekdaysOnly)
            .put("canNotify", Reminders.canNotify(activity))
            .put("screenTime", ScreenTime.allowed(activity))
            .toString()
    }

    @JavascriptInterface
    fun setReminder(on: Boolean, minutes: Int, weekdaysOnly: Boolean) {
        Reminders.save(activity, Reminders.Setting(on, minutes.coerceIn(0, 1439), weekdaysOnly))
        if (on) activity.runOnUiThread { activity.askToNotify() }
    }

    @JavascriptInterface
    fun openUsageAccess() = activity.runOnUiThread { activity.openUsageAccess() }

    @JavascriptInterface
    fun openNotifications() = activity.runOnUiThread { activity.openNotifications() }

    @JavascriptInterface
    fun saveFile(name: String, text: String) = activity.runOnUiThread { activity.saveFile(name, text) }

    @JavascriptInterface
    fun pickBackup() = activity.runOnUiThread { activity.pickBackup() }
}
