package com.zeph.goaltracker

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteException
import android.database.sqlite.SQLiteOpenHelper
import org.json.JSONObject

/** Every saved item is one row: a path such as "habits/bible" and its JSON. */
class Store private constructor(context: Context) :
    SQLiteOpenHelper(context, "goals.db", null, 1) {

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("CREATE TABLE docs (path TEXT PRIMARY KEY, body TEXT NOT NULL)")
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

    /** All rows as one JSON object, keyed by path. */
    fun loadAll(): String {
        val all = JSONObject()
        readableDatabase.rawQuery("SELECT path, body FROM docs", null).use { rows ->
            while (rows.moveToNext()) all.put(rows.getString(0), JSONObject(rows.getString(1)))
        }
        return all.toString()
    }

    fun list(collection: String): List<JSONObject> {
        val found = mutableListOf<JSONObject>()
        readableDatabase.rawQuery(
            "SELECT body FROM docs WHERE substr(path, 1, ?) = ?",
            arrayOf((collection.length + 1).toString(), "$collection/"),
        ).use { rows ->
            while (rows.moveToNext()) found += JSONObject(rows.getString(0))
        }
        return found
    }

    fun put(path: String, body: String): Boolean = attempt { write(it, path, body) }

    fun remove(path: String): Boolean = attempt { it.delete("docs", "path = ?", arrayOf(path)) }

    /** Swaps everything for the given items. If any part fails, nothing changes. */
    fun replaceAll(all: JSONObject): Boolean = attempt { db ->
        db.delete("docs", null, null)
        for (path in all.keys()) write(db, path, all.getJSONObject(path).toString())
    }

    private fun write(db: SQLiteDatabase, path: String, body: String) {
        val row = ContentValues()
        row.put("path", path)
        row.put("body", body)
        db.insertWithOnConflict("docs", null, row, SQLiteDatabase.CONFLICT_REPLACE)
            .also { if (it == -1L) throw SQLiteException("Could not save $path") }
    }

    private fun attempt(work: (SQLiteDatabase) -> Unit): Boolean = try {
        val db = writableDatabase
        db.beginTransaction()
        try {
            work(db)
            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
        true
    } catch (e: SQLiteException) {
        false
    }

    companion object {
        @Volatile
        private var shared: Store? = null

        fun get(context: Context): Store = shared ?: synchronized(this) {
            shared ?: Store(context.applicationContext).also { shared = it }
        }
    }
}
