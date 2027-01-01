package com.zeph.goaltracker

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.drawable.Drawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.AlarmClock
import android.provider.DocumentsContract
import android.provider.Settings
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.Toast
import java.io.IOException
import java.util.Calendar
import org.json.JSONObject

private const val PAGE = "file:///android_asset/index.html"
private const val DOWNLOADS = "https://github.com/zmkraus32/morning-routine/releases/latest"
private const val SAVE = 1
private const val PICK = 2
private const val FOLDER = 3

/** Shows the tracker page and handles the parts only the phone can do. */
class MainActivity : Activity() {
    lateinit var web: WebView
        private set
    private var saving: String? = null
    private lateinit var root: FrameLayout

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.setBackgroundColor(Color.TRANSPARENT)
        web.settings.javaScriptEnabled = true
        web.settings.allowFileAccess = false
        web.settings.allowContentAccess = false
        web.addJavascriptInterface(Native(this, Store.get(this)), "Native")
        web.webViewClient = object : WebViewClient() {
            // Only the app's own page may load.
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) =
                request.url.toString().substringBefore('#') != PAGE

            override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                recreate()
                return true
            }
        }

        val root = FrameLayout(this)
        this.root = root
        root.addView(web)
        root.setOnApplyWindowInsetsListener { view, insets ->
            if (Build.VERSION.SDK_INT >= 30) {
                val edges = insets.getInsets(
                    WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or
                        WindowInsets.Type.ime(),
                )
                view.setPadding(edges.left, edges.top, edges.right, edges.bottom)
                WindowInsets.CONSUMED
            } else {
                insets
            }
        }
        setContentView(root)
        if (Build.VERSION.SDK_INT >= 30) {
            window.setDecorFitsSystemWindows(false)
        }
        applyTheme(getSharedPreferences("look", 0).getString("theme", "") ?: "")
        web.loadUrl(PAGE)
        Reminders.schedule(this)
    }

    /** Colors the edges behind the status and navigation bars, and picks icons that show up on them. */
    fun applyTheme(theme: String) {
        val look = Configuration(resources.configuration)
        val phone = look.uiMode and Configuration.UI_MODE_NIGHT_MASK
        val mode = when (theme) {
            "light" -> Configuration.UI_MODE_NIGHT_NO
            "dark" -> Configuration.UI_MODE_NIGHT_YES
            else -> phone
        }
        look.uiMode = look.uiMode and Configuration.UI_MODE_NIGHT_MASK.inv() or mode
        val colors = createConfigurationContext(look)
        root.background = Backdrop(colors.getColor(R.color.sky), colors.getColor(R.color.page))
        if (Build.VERSION.SDK_INT >= 30) {
            // Dark icons on the light theme, light icons on the dark one.
            val darkIcons = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or
                WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
            val night = mode == Configuration.UI_MODE_NIGHT_YES
            window.insetsController?.setSystemBarsAppearance(if (night) 0 else darkIcons, darkIcons)
        }
    }

    override fun onResume() {
        super.onResume()
        refreshPage()
    }

    override fun onPause() {
        refreshPage() // saves any notes still being typed
        super.onPause()
    }

    override fun onStop() {
        super.onStop()
        // Data only changes while the app is open, so leaving it is the time to back up.
        Backups.saveIfChanged(this)
    }

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }

    /** The page listens for this to save drafts, notice a new day and re-read phone settings. */
    private fun refreshPage() =
        web.evaluateJavascript("document.dispatchEvent(new Event('visibilitychange'))", null)

    @Deprecated("Still the simplest way to handle back with the predictive animation turned off")
    override fun onBackPressed() {
        val closeForm = "(d => { if (d) d.close(); return !!d })(document.querySelector('dialog[open]'))"
        web.evaluateJavascript(closeForm) { closed ->
            when {
                closed == "true" -> Unit
                web.canGoBack() -> web.goBack()
                else -> moveTaskToBack(true)
            }
        }
    }

    fun askToNotify() {
        if (Build.VERSION.SDK_INT >= 33 && !Reminders.canNotify(this)) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 0)
        }
    }

    override fun onRequestPermissionsResult(code: Int, names: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, names, results)
        refreshPage()
    }

    /** The wake-up time and whether it's for weekdays only, as last set here. */
    fun alarmChoice(): Pair<Int, Boolean> = getSharedPreferences("alarm", MODE_PRIVATE).run {
        getInt("minutes", 6 * 60) to getBoolean("weekdays", true)
    }

    /** Adds the alarm in the phone's own Clock app, which rings reliably. */
    fun setAlarm(minutes: Int, weekdaysOnly: Boolean) {
        val days = ArrayList(
            if (weekdaysOnly) (Calendar.MONDAY..Calendar.FRIDAY).toList()
            else (Calendar.SUNDAY..Calendar.SATURDAY).toList(),
        )
        val intent = Intent(AlarmClock.ACTION_SET_ALARM)
            .putExtra(AlarmClock.EXTRA_HOUR, minutes / 60)
            .putExtra(AlarmClock.EXTRA_MINUTES, minutes % 60)
            .putExtra(AlarmClock.EXTRA_DAYS, days)
            .putExtra(AlarmClock.EXTRA_MESSAGE, getString(R.string.app_name))
            .putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        try {
            startActivity(intent)
            getSharedPreferences("alarm", MODE_PRIVATE).edit()
                .putInt("minutes", minutes).putBoolean("weekdays", weekdaysOnly).apply()
            // The Clock app needs a moment before Android reports the new alarm.
            for (wait in longArrayOf(1500, 5000)) web.postDelayed({ refreshPage() }, wait)
        } catch (e: ActivityNotFoundException) {
            toast("Your phone doesn't have a Clock app that can take this. Set the alarm there yourself.")
        }
    }

    fun chooseBackupFolder() = pick(
        Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).putExtra(
            DocumentsContract.EXTRA_INITIAL_URI,
            DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:Documents"),
        ),
        FOLDER,
    )

    fun openNotifications() = open(
        Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
            .putExtra(Settings.EXTRA_APP_PACKAGE, packageName),
    )

    fun openUsageAccess() = open(
        Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS, Uri.parse("package:$packageName")),
        Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS),
    )

    fun openDownloads() = openPage(DOWNLOADS)

    fun openPage(address: String) = open(
        Intent(Intent.ACTION_VIEW, Uri.parse(address)).addCategory(Intent.CATEGORY_BROWSABLE),
    )

    fun share(text: String) = open(
        Intent.createChooser(
            Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), null,
        ),
    )

    private fun open(vararg choices: Intent) {
        for (intent in choices) {
            try {
                return startActivity(intent)
            } catch (e: ActivityNotFoundException) {
                continue
            }
        }
        toast("Your phone doesn't have an app that can open this.")
    }

    fun saveFile(name: String, text: String) {
        saving = text
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("application/json")
            .putExtra(Intent.EXTRA_TITLE, name)
        pick(intent, SAVE)
    }

    fun pickBackup() = pick(
        Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), PICK,
    )

    private fun pick(intent: Intent, code: Int) = try {
        startActivityForResult(intent, code)
    } catch (e: ActivityNotFoundException) {
        toast("Your phone doesn't have a file picker.")
    }

    @Deprecated("Used here to avoid a library for two file pickers")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val file = data?.data
        if (resultCode != RESULT_OK || file == null) return
        try {
            if (requestCode == FOLDER) {
                Backups.useFolder(this, file)
                Backups.saveIfChanged(this) { runOnUiThread { if (!isDestroyed) refreshPage() } }
            } else if (requestCode == SAVE) {
                val text = saving ?: throw IOException("Nothing to save")
                val out = contentResolver.openOutputStream(file, "wt") ?: throw IOException("No file")
                out.use { it.write(text.toByteArray()) }
                saving = null
                toast("Copy saved")
            } else {
                val input = contentResolver.openInputStream(file) ?: throw IOException("No file")
                giveBackup(input.use { it.readBytes().toString(Charsets.UTF_8) })
            }
        } catch (e: IOException) {
            toast("That didn't work. Try another file or folder.")
        } catch (e: SecurityException) {
            toast("The app isn't allowed to use that file. Try another one.")
        }
    }

    /** Hands the text of a saved copy to the page, which checks it and restores it. */
    fun giveBackup(text: String) =
        web.evaluateJavascript("window.nativeApp?.onBackup?.(${JSONObject.quote(text)})", null)

    private fun toast(message: String) = Toast.makeText(this, message, Toast.LENGTH_LONG).show()
}

/** Sky behind the status bar, page color behind the navigation bar. */
private class Backdrop(private val top: Int, private val bottom: Int) : Drawable() {
    private val paint = Paint()

    override fun draw(canvas: Canvas) {
        val middle = bounds.exactCenterY()
        paint.color = top
        canvas.drawRect(0f, 0f, bounds.right.toFloat(), middle, paint)
        paint.color = bottom
        canvas.drawRect(0f, middle, bounds.right.toFloat(), bounds.bottom.toFloat(), paint)
    }

    override fun setAlpha(alpha: Int) = Unit
    override fun setColorFilter(filter: ColorFilter?) = Unit

    @Deprecated("Required by Drawable")
    override fun getOpacity() = PixelFormat.OPAQUE
}
