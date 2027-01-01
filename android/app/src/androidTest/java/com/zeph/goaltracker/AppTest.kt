package com.zeph.goaltracker

import android.Manifest
import android.app.Activity
import android.app.Instrumentation
import android.app.Notification
import android.app.NotificationManager
import android.content.Intent
import android.content.IntentFilter
import android.net.Uri
import android.os.Build
import android.os.ParcelFileDescriptor
import android.provider.DocumentsContract
import android.os.SystemClock
import android.view.WindowInsetsController
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.regex.Pattern
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Runs the real page in the real app. Leaves its sample data in place for the screenshots. */
@RunWith(AndroidJUnit4::class)
class AppTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val today = LocalDate.now().toEpochDay()

    private fun ActivityScenario<MainActivity>.js(code: String): String {
        val done = CountDownLatch(1)
        var answer = ""
        onActivity { it.web.evaluateJavascript(code) { value -> answer = value; done.countDown() } }
        assertTrue("No answer for: $code", done.await(20, TimeUnit.SECONDS))
        return answer
    }

    private fun ActivityScenario<MainActivity>.waitFor(code: String) {
        val end = SystemClock.elapsedRealtime() + 30_000
        while (js("!!($code)") != "true") {
            assertTrue(
                "Timed out: $code\nPage: ${js("document.body.innerText.slice(0,600)")}",
                SystemClock.elapsedRealtime() < end,
            )
            SystemClock.sleep(200)
        }
    }

    private fun answer(action: String, file: File, work: () -> Unit) {
        val filter = IntentFilter(action).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            addDataType("*/*")
        }
        val result = Instrumentation.ActivityResult(Activity.RESULT_OK, Intent().setData(Uri.fromFile(file)))
        val tools = InstrumentationRegistry.getInstrumentation()
        val monitor = tools.addMonitor(filter, result, true)
        try {
            work()
            assertEquals("The file picker should open once", 1, monitor.hits)
        } finally {
            tools.removeMonitor(monitor)
        }
    }

    private val backup = """
        {"version":1,
         "habits":[
          {"id":"wake","title":"Wake up","morning":true,"order":1,"timesPerWeek":5,"created":${today - 9},"done":[]},
          {"id":"bible","title":"Read the Bible","kind":"bible","morning":true,"short":true,"order":2,"timesPerWeek":5,"created":${today - 9},"done":[]},
          {"id":"check","title":"Check in on yesterday","kind":"sweets","morning":true,"order":3,"timesPerWeek":7,"created":${today - 9},"done":[]}],
         "goals":[{"id":"nt","title":"Read the New Testament","source":"nt","start":${today - 9},"target":260,"unit":"chapters","current":0,"created":${today - 9},"deadline":${today + 300},"milestones":[]}],
         "reviews":[],"readings":[],"activities":[],"health":[],"projects":[],"days":[],"books":[]}
    """

    @Test fun restoresLogsAndKeepsData() {
        Store.get(context).replaceAll(JSONObject())
        ActivityScenario.launch(MainActivity::class.java).use { app ->
            app.waitFor("document.getElementById('setup')?.offsetParent")

            app.onActivity { it.giveBackup("not a backup") }
            app.waitFor("document.getElementById('tt').textContent.includes('Nothing was changed')")

            // Stand in for the phone's file picker, choosing a real file.
            val copy = File(context.cacheDir, "copy.json").apply { writeText(backup) }
            answer(Intent.ACTION_OPEN_DOCUMENT, copy) {
                app.js("document.querySelector('#setup [data-restore]').click()")
                app.waitFor("document.getElementById('c-wake')")
            }
            app.js("document.getElementById('c-wake').click()")
            app.waitFor("document.getElementById('morning').innerText.includes('1 of 3 done')")

            app.js("document.getElementById('c-bible').click()")
            app.waitFor("document.getElementById('db').open")
            app.js("document.getElementById('bp').value = 'It’s a “test” prayer'")
            app.js("document.querySelector('#fb .main').click()")
            app.waitFor("document.getElementById('morning').innerText.includes('Matthew 1, prayer saved')")
        }
        // A fresh start has to find everything in the phone's own storage.
        ActivityScenario.launch(MainActivity::class.java).use { app ->
            app.waitFor("document.getElementById('morning')?.innerText.includes('2 of 3 done')")
            app.waitFor("document.getElementById('morning').innerText.includes('1 of 260 chapters')")
            val saved = File(context.cacheDir, "saved.json").apply { delete() }
            answer(Intent.ACTION_CREATE_DOCUMENT, saved) {
                app.js("location.hash = 'profile'")
                app.waitFor("document.getElementById('dl')?.offsetParent")
                app.js("document.getElementById('dl').click()")
                val end = SystemClock.elapsedRealtime() + 20_000
                while (saved.length() == 0L && SystemClock.elapsedRealtime() < end) SystemClock.sleep(100)
            }
            val copied = JSONObject(saved.readText())
            assertEquals(3, copied.getJSONArray("habits").length())
            assertEquals("Matthew", copied.getJSONArray("readings").getJSONObject(0).getString("book"))
            app.waitFor("document.fonts.check('500 20px Jost') && document.fonts.check('16px Figtree')")
        }
        assertEquals(listOf("Check in on yesterday"), stepsLeft(Store.get(context).list("habits"), today))
        assertEquals("It’s a “test” prayer", Store.get(context).list("readings").single().getString("prayer"))
    }

    private val device = InstrumentationRegistry.getInstrumentation().uiAutomation

    @Test fun reminderShowsTheNextStep() {
        device.grantRuntimePermission(context.packageName, Manifest.permission.POST_NOTIFICATIONS)
        Reminders.show(context, listOf("Walk the dog", "Read the Bible"))
        val manager = context.getSystemService(NotificationManager::class.java)
        val end = SystemClock.elapsedRealtime() + 10_000
        while (manager.activeNotifications.isEmpty() && SystemClock.elapsedRealtime() < end) SystemClock.sleep(100)
        val shown = manager.activeNotifications.single().notification.extras
        assertEquals("Morning routine: 2 steps left", shown.getString(Notification.EXTRA_TITLE))
        assertEquals("Next up: Walk the dog", shown.getString(Notification.EXTRA_TEXT))
        manager.cancelAll()
    }

    @Test fun screenTimeNeedsPermissionAndThenReads() {
        fun usageAccess(mode: String) = ParcelFileDescriptor.AutoCloseInputStream(
            device.executeShellCommand("appops set ${context.packageName} GET_USAGE_STATS $mode"),
        ).use { it.readBytes() }
        val yesterday = LocalDate.now().minusDays(1)
        usageAccess("ignore")
        assertEquals(false, ScreenTime.allowed(context))
        assertEquals(-1, ScreenTime.minutes(context, yesterday))
        usageAccess("allow")
        assertEquals(true, ScreenTime.allowed(context))
        assertTrue(ScreenTime.minutes(context, yesterday) in -1..1440)
    }

    @Test fun alarmGoesToTheClockAndTheReminderFollows() {
        Reminders.save(context, Reminders.Setting(true, 360, false, followAlarm = true))
        ActivityScenario.launch(MainActivity::class.java).use { app ->
            app.waitFor("document.getElementById('sub').innerText.length > 0 && window.nativeApp")
            app.js("window.nativeApp.setAlarm(340, false)")
            val end = SystemClock.elapsedRealtime() + 30_000
            while (Reminders.nextAlarm(context) == null && SystemClock.elapsedRealtime() < end) SystemClock.sleep(200)
        }
        val alarm = Instant.ofEpochMilli(Reminders.nextAlarm(context)!!).atZone(ZoneId.systemDefault())
        assertEquals("05:40", alarm.toLocalTime().toString())
        // The phone's own broadcast should have moved the reminder, without the app being asked.
        val prefs = context.getSharedPreferences("reminder", 0)
        val wanted = alarm.plusMinutes(10).toInstant().toEpochMilli()
        val end = SystemClock.elapsedRealtime() + 20_000
        while (prefs.getLong("waiting", 0) != wanted && SystemClock.elapsedRealtime() < end) SystemClock.sleep(200)
        assertEquals(wanted, prefs.getLong("waiting", 0))
        Reminders.save(context, Reminders.Setting(false, 360, true))
    }

    @Test fun backupsSaveThemselvesAndRestore() {
        val store = Store.get(context)
        store.replaceAll(JSONObject().put("habits/a", JSONObject("""{"id":"a","title":"First","timesPerWeek":5,"created":1,"done":[]}""")))
        val screen = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation())
        ActivityScenario.launch(MainActivity::class.java).use { app ->
            app.waitFor("document.getElementById('sub').innerText.includes('habit')")
            app.js("window.nativeApp.chooseBackupFolder()")
            screen.wait(Until.findObject(By.text(Pattern.compile("use this folder", Pattern.CASE_INSENSITIVE))), 30_000).click()
            screen.wait(Until.findObject(By.text(Pattern.compile("allow", Pattern.CASE_INSENSITIVE))), 15_000).click()
            app.waitFor("window.nativeApp.state().backupAt > 0")
            assertEquals(false, Backups.status(context).failed)
            val folder = Uri.parse(context.getSharedPreferences("backup", 0).getString("folder", null))
            fun saved() = Backups.files(context, folder).filterKeys { it.startsWith("morning-routine-backup-") }
            fun text() = context.contentResolver.openInputStream(saved().values.single())!!.use { it.readBytes().toString(Charsets.UTF_8) }
            assertTrue(text().contains("First"))

            // A change, then leaving the app, updates today's file without adding another.
            store.put("habits/a", """{"id":"a","title":"Second","timesPerWeek":5,"created":1,"done":[]}""")
            screen.pressHome()
            val end = SystemClock.elapsedRealtime() + 20_000
            while (!text().contains("Second") && SystemClock.elapsedRealtime() < end) SystemClock.sleep(200)
            val copy = text()
            assertTrue(copy.contains("Second"))

            // An empty app must not replace it, and the file restores through the page.
            store.replaceAll(JSONObject())
            val tried = CountDownLatch(1)
            Backups.saveIfChanged(context) { tried.countDown() }
            assertTrue(tried.await(10, TimeUnit.SECONDS))
            assertTrue(text().contains("Second"))
            context.startActivity(Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            app.onActivity { it.giveBackup(copy) }
            app.waitFor("document.getElementById('habits').innerText.includes('Second')")
            saved().values.forEach { DocumentsContract.deleteDocument(context.contentResolver, it) }
        }
        Backups.stop(context)
        assertEquals(false, Backups.status(context).on)
    }

    @Test fun readsTheBibleOfflineAndLinksToOthers() {
        val tools = InstrumentationRegistry.getInstrumentation()
        val blocked = Instrumentation.ActivityResult(Activity.RESULT_CANCELED, null)
        ActivityScenario.launch(MainActivity::class.java).use { app ->
            app.waitFor("document.getElementById('sub') && window.nativeApp")
            app.js("location.hash = 'read-REV-22'")
            app.waitFor("document.getElementById('rdt').innerText.includes('The grace of the Lord Jesus')")
            app.js("location.hash = 'read-PSA-23'")
            app.waitFor("document.getElementById('rdt').innerText.includes('is my shepherd')")
            val pages = tools.addMonitor(
                IntentFilter(Intent.ACTION_VIEW).apply {
                    addCategory(Intent.CATEGORY_BROWSABLE)
                    addDataScheme("https")
                    addDataAuthority("www.bible.com", null)
                },
                blocked, true,
            )
            app.js("document.querySelector('#rdv a').click()")
            val end = SystemClock.elapsedRealtime() + 15_000
            while (pages.hits == 0 && SystemClock.elapsedRealtime() < end) SystemClock.sleep(100)
            assertEquals(1, pages.hits)
            tools.removeMonitor(pages)
            app.waitFor("document.getElementById('title').textContent === 'Psalm 23'")
        }
    }

    @Test fun chosenColorsReachTheScreenEdges() {
        if (Build.VERSION.SDK_INT < 30) return
        ActivityScenario.launch(MainActivity::class.java).use { app ->
            app.waitFor("document.getElementById('sub') && window.nativeApp")
            app.js("location.hash = 'profile'")
            app.waitFor("document.getElementById('pname').offsetParent")
            fun lightIcons(): Boolean {
                var found = false
                app.onActivity { found = it.window.insetsController!!.systemBarsAppearance and WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS == 0 }
                return found
            }
            for ((choice, expected) in listOf("dark" to true, "light" to false)) {
                app.js("document.getElementById('pth-$choice').click()")
                app.waitFor("document.documentElement.dataset.theme === '$choice'")
                val end = SystemClock.elapsedRealtime() + 10_000
                while (lightIcons() != expected && SystemClock.elapsedRealtime() < end) SystemClock.sleep(100)
                assertEquals(expected, lightIcons())
            }
            app.js("document.getElementById('pth-auto').click()")
            app.waitFor("!document.documentElement.dataset.theme")
            app.js("location.hash = 'today'")
        }
    }

    @Test fun feedbackAndUpdatesLeaveTheApp() {
        val tools = InstrumentationRegistry.getInstrumentation()
        val blocked = Instrumentation.ActivityResult(Activity.RESULT_CANCELED, null)
        ActivityScenario.launch(MainActivity::class.java).use { app ->
            app.waitFor("document.getElementById('sub') && window.nativeApp")
            val shares = tools.addMonitor(IntentFilter(Intent.ACTION_CHOOSER), blocked, true)
            app.js("document.getElementById('fbk').click()")
            val pages = tools.addMonitor(
                IntentFilter(Intent.ACTION_VIEW).apply {
                    addCategory(Intent.CATEGORY_BROWSABLE)
                    addDataScheme("https")
                },
                blocked, true,
            )
            app.js("document.getElementById('updb').click()")
            val end = SystemClock.elapsedRealtime() + 15_000
            while ((shares.hits == 0 || pages.hits == 0) && SystemClock.elapsedRealtime() < end) SystemClock.sleep(100)
            assertEquals(listOf(1, 1), listOf(shares.hits, pages.hits))
            tools.removeMonitor(shares)
            tools.removeMonitor(pages)
            assertTrue(app.js("window.nativeApp.about()").contains("Android"))
            app.js("window.nativeApp.askLater()")
            app.waitFor("Date.now() - window.nativeApp.state().askedAt < 60000")
        }
    }
}
