package com.zeph.goaltracker

import android.app.AppOpsManager
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.Intent
import android.os.Process
import java.time.LocalDate
import java.time.ZoneId

/** One line of the phone's usage log. */
data class Use(val time: Long, val app: String, val screen: String, val kind: Kind) {
    enum class Kind { OPENED, CLOSED, SCREEN_OFF }
}

/** Time between start and end with any app open, leaving out the ones to skip (the home screen). */
fun openMillis(log: List<Use>, start: Long, end: Long, skip: Set<String>): Long {
    val open = mutableSetOf<String>()
    var since = 0L
    var total = 0L
    fun count(until: Long) {
        if (open.isNotEmpty()) total += maxOf(0, minOf(until, end) - maxOf(since, start))
        since = until
    }
    for (use in log) {
        count(use.time)
        val key = "${use.app}/${use.screen}"
        when (use.kind) {
            Use.Kind.OPENED -> if (use.app !in skip) open += key
            Use.Kind.CLOSED -> open -= key
            Use.Kind.SCREEN_OFF -> open.clear()
        }
    }
    count(end)
    return total
}

object ScreenTime {
    fun allowed(context: Context): Boolean =
        context.getSystemService(AppOpsManager::class.java).checkOpNoThrow(
            AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName,
        ) == AppOpsManager.MODE_ALLOWED

    /** Minutes for a past day, or -1 if there's no permission or the phone no longer has that day. */
    fun minutes(context: Context, day: LocalDate): Int {
        if (!allowed(context) || !day.isBefore(LocalDate.now())) return -1
        val zone = ZoneId.systemDefault()
        val start = day.atStartOfDay(zone).toInstant().toEpochMilli()
        val end = day.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli()
        // Look back a little so an app already open at midnight is counted from midnight.
        val events = context.getSystemService(UsageStatsManager::class.java)
            .queryEvents(start - 6 * 3_600_000L, end) ?: return -1
        val log = mutableListOf<Use>()
        val event = UsageEvents.Event()
        while (events.getNextEvent(event)) {
            val kind = when (event.eventType) {
                1 -> Use.Kind.OPENED // ACTIVITY_RESUMED
                2, 23 -> Use.Kind.CLOSED // ACTIVITY_PAUSED, ACTIVITY_STOPPED
                16, 26 -> Use.Kind.SCREEN_OFF // SCREEN_NON_INTERACTIVE, DEVICE_SHUTDOWN
                else -> continue
            }
            log += Use(event.timeStamp, event.packageName.orEmpty(), event.className.orEmpty(), kind)
        }
        if (log.none { it.time >= start }) return -1
        val home = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
        val launchers = context.packageManager.queryIntentActivities(home, 0)
            .map { it.activityInfo.packageName }.filter { it != "com.android.settings" }.toSet()
        return (openMillis(log, start, end, launchers) / 60_000).toInt()
    }
}
