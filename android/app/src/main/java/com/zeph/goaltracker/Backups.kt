package com.zeph.goaltracker

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import java.io.IOException
import java.time.LocalDate
import java.util.concurrent.Executors
import org.json.JSONArray
import org.json.JSONObject

private const val KEEP = 14
private val NAME = Regex("""morning-routine-backup-\d{4}-\d\d-\d\d( \(\d+\))?\.json""")

/** The backups to delete: all but the newest ones, and never any other file in the folder. */
fun oldBackups(names: Collection<String>): List<String> =
    names.filter { NAME.matches(it) }.sortedDescending().drop(KEEP)

/** The same layout as the page's own saved copy, so it restores the same way. */
fun backupText(docs: JSONObject): String {
    val lists = sortedMapOf("habits" to JSONArray(), "goals" to JSONArray())
    for (path in docs.keys().asSequence().sorted()) {
        lists.getOrPut(path.substringBefore('/')) { JSONArray() }.put(docs.getJSONObject(path))
    }
    val all = JSONObject().put("version", 1)
    for ((name, items) in lists) all.put(name, items)
    return all.toString(2)
}

/** Saves one file a day to a folder the user picked, whenever something has changed. */
object Backups {
    data class Status(val on: Boolean, val at: Long, val failed: Boolean)

    private val worker = Executors.newSingleThreadExecutor()

    private fun prefs(context: Context) = context.getSharedPreferences("backup", Context.MODE_PRIVATE)

    fun status(context: Context): Status = prefs(context).run {
        Status(contains("folder"), getLong("at", 0), getBoolean("failed", false))
    }

    fun useFolder(context: Context, folder: Uri) {
        stop(context)
        context.contentResolver.takePersistableUriPermission(
            folder, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
        )
        prefs(context).edit().putString("folder", folder.toString()).apply()
    }

    fun stop(context: Context) {
        val resolver = context.contentResolver
        for (grant in resolver.persistedUriPermissions) {
            resolver.releasePersistableUriPermission(
                grant.uri, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
            )
        }
        prefs(context).edit().clear().apply()
    }

    /** Runs off the main thread. Calls back there too, with whether a new backup was tried. */
    fun saveIfChanged(context: Context, done: (Boolean) -> Unit = {}) {
        val app = context.applicationContext
        worker.execute { done(save(app)) }
    }

    private fun save(context: Context): Boolean {
        val prefs = prefs(context)
        val folder = Uri.parse(prefs.getString("folder", null) ?: return false)
        val docs = JSONObject(Store.get(context).loadAll())
        if (docs.length() == 0) return false // never replace a backup with nothing
        val text = backupText(docs)
        val print = "${text.length}:${text.hashCode()}"
        if (print == prefs.getString("print", null) && !prefs.getBoolean("failed", false)) return false
        val today = LocalDate.now().toString()
        try {
            // Reuse today's file only if this install made it. Otherwise make a new one, so a
            // fresh install can't write over a backup from before.
            val mine = prefs.getString("file", null)?.takeIf { prefs.getString("day", null) == today }
            val file = mine?.let(Uri::parse)?.takeIf { write(context, it, text) }
                ?: create(context, folder, "morning-routine-backup-$today.json").also {
                    if (!write(context, it, text)) throw IOException("Could not write the backup")
                }
            prefs.edit()
                .putString("file", file.toString()).putString("day", today).putString("print", print)
                .putLong("at", System.currentTimeMillis()).putBoolean("failed", false)
                .apply()
        } catch (e: Exception) { // the folder may be gone or its permission taken back
            prefs.edit().putBoolean("failed", true).apply()
            return true
        }
        try {
            tidy(context, folder)
        } catch (e: Exception) {
            // The new backup is safe. Old ones can wait for next time.
        }
        return true
    }

    private fun create(context: Context, folder: Uri, name: String): Uri {
        val parent = DocumentsContract.buildDocumentUriUsingTree(
            folder, DocumentsContract.getTreeDocumentId(folder),
        )
        return DocumentsContract.createDocument(context.contentResolver, parent, "application/json", name)
            ?: throw IOException("Could not create the backup")
    }

    private fun write(context: Context, file: Uri, text: String): Boolean = try {
        val out = context.contentResolver.openOutputStream(file, "wt")
        out?.use { it.write(text.toByteArray()) }
        out != null
    } catch (e: IOException) {
        false
    } catch (e: IllegalArgumentException) { // the file was deleted
        false
    } catch (e: SecurityException) {
        false
    }

    /** Names of the files in the folder, with their addresses. */
    fun files(context: Context, folder: Uri): Map<String, Uri> {
        val found = mutableMapOf<String, Uri>()
        val list = DocumentsContract.buildChildDocumentsUriUsingTree(
            folder, DocumentsContract.getTreeDocumentId(folder),
        )
        val columns = arrayOf(
            DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_DOCUMENT_ID,
        )
        context.contentResolver.query(list, columns, null, null, null)?.use { rows ->
            while (rows.moveToNext()) {
                found[rows.getString(0)] = DocumentsContract.buildDocumentUriUsingTree(folder, rows.getString(1))
            }
        }
        return found
    }

    private fun tidy(context: Context, folder: Uri) {
        val files = files(context, folder)
        for (name in oldBackups(files.keys)) {
            DocumentsContract.deleteDocument(context.contentResolver, files.getValue(name))
        }
    }
}
