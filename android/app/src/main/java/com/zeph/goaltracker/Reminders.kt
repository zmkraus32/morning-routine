package com.zeph.goaltracker

import android.Manifest
import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import java.time.DayOfWeek
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import org.json.JSONObject

private const val ACTION_REMIND = "com.zeph.goaltracker.REMIND"
private const val CHANNEL = "morning"

/** The next time the reminder should go off, always later than now. */
fun nextReminder(now: ZonedDateTime, minutes: Int, weekdaysOnly: Boolean): ZonedDateTime {
    var day = now.toLocalDate()
    while (true) {
        val at = day.atTime(minutes / 60, minutes % 60).atZone(now.zone)
        val weekend = day.dayOfWeek == DayOfWeek.SATURDAY || day.dayOfWeek == DayOfWeek.SUNDAY
        if (at.isAfter(now) && !(weekdaysOnly && weekend)) return at
        day = day.plusDays(1)
    }
}

private const val MINUTE = 60_000L
private const val AFTER_ALARM = 10 * MINUTE

/**
 * When to remind if it should follow the phone's alarm: ten minutes after it rings.
 * Once an alarm rings, Android reports the following one instead, so a reminder already
 * waiting for the alarm that just rang is kept. A snoozed alarm moves it later.
 * Null means there's no morning alarm to follow.
 */
fun afterAlarm(now: Long, waiting: Long, nextAlarm: Long?, zone: ZoneId): Long? {
    if (nextAlarm != null && nextAlarm > now && nextAlarm - now <= 30 * MINUTE && isMorning(nextAlarm, zone)) {
        return nextAlarm + AFTER_ALARM
    }
    if (waiting > now && waiting - AFTER_ALARM <= now) return waiting
    return nextAlarm?.takeIf { it > now && isMorning(it, zone) }?.plus(AFTER_ALARM)
}

private fun isMorning(time: Long, zone: ZoneId): Boolean =
    Instant.ofEpochMilli(time).atZone(zone).hour in 3..11

/** Titles of the morning steps not checked off yet, in order. */
fun stepsLeft(habits: List<JSONObject>, today: Long): List<String> = habits
    .filter { it.optBoolean("morning") }
    .filter { habit ->
        val done = habit.optJSONArray("done")
        done == null || (0 until done.length()).none { done.optLong(it) == today }
    }
    .sortedBy { it.optDouble("order", 99.0) }
    .map { it.optString("title") }

object Reminders {
    data class Setting(
        val on: Boolean,
        val minutes: Int,
        val weekdaysOnly: Boolean,
        val followAlarm: Boolean = false,
    )

    private fun prefs(context: Context) = context.getSharedPreferences("reminder", Context.MODE_PRIVATE)

    fun setting(context: Context): Setting = prefs(context).run {
        Setting(getBoolean("on", false), getInt("minutes", 6 * 60), getBoolean("weekdays", true), getBoolean("follow", false))
    }

    fun save(context: Context, setting: Setting) {
        prefs(context).edit()
            .putBoolean("on", setting.on)
            .putInt("minutes", setting.minutes)
            .putBoolean("weekdays", setting.weekdaysOnly)
            .putBoolean("follow", setting.followAlarm)
            .remove("waiting")
            .apply()
        schedule(context)
    }

    fun schedule(context: Context) {
        val setting = setting(context)
        val alarms = context.getSystemService(AlarmManager::class.java)
        val pending = PendingIntent.getBroadcast(
            context, 0,
            Intent(context, ReminderReceiver::class.java).setAction(ACTION_REMIND),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        if (!setting.on) {
            alarms.cancel(pending)
            return
        }
        val now = ZonedDateTime.now()
        val followed = if (setting.followAlarm) {
            afterAlarm(
                now.toInstant().toEpochMilli(), prefs(context).getLong("waiting", 0),
                nextAlarm(context), now.zone,
            )
        } else {
            null
        }
        prefs(context).edit().putLong("waiting", followed ?: 0).apply()
        val next = followed
            ?: nextReminder(now, setting.minutes, setting.weekdaysOnly).toInstant().toEpochMilli()
        // Inexact on purpose: it needs no special permission, but can arrive a little late.
        alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, next, pending)
    }

    /** The next alarm set in any clock app, or null. */
    fun nextAlarm(context: Context): Long? =
        context.getSystemService(AlarmManager::class.java).nextAlarmClock?.triggerTime

    fun canNotify(context: Context): Boolean =
        context.getSystemService(NotificationManager::class.java).areNotificationsEnabled() &&
            (Build.VERSION.SDK_INT < 33 || context.checkSelfPermission(
                Manifest.permission.POST_NOTIFICATIONS,
            ) == PackageManager.PERMISSION_GRANTED)

    fun show(context: Context, steps: List<String>) {
        if (steps.isEmpty() || !canNotify(context)) return
        val manager = context.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL, "Morning reminder", NotificationManager.IMPORTANCE_DEFAULT),
        )
        val open = PendingIntent.getActivity(
            context, 1, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE,
        )
        val left = if (steps.size == 1) "1 step left" else "${steps.size} steps left"
        manager.notify(
            1,
            Notification.Builder(context, CHANNEL)
                .setSmallIcon(R.drawable.ic_reminder)
                .setContentTitle("Morning routine: $left")
                .setContentText("Next up: ${steps.first()}")
                .setContentIntent(open)
                .setAutoCancel(true)
                .build(),
        )
    }
}

class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == ACTION_REMIND) {
            val today = LocalDate.now().toEpochDay()
            Reminders.show(context, stepsLeft(Store.get(context).list("habits"), today))
        }
        // Alarms fire once and are cleared by a restart, so always set the next one.
        Reminders.schedule(context)
    }
}
