package com.zeph.goaltracker

import com.zeph.goaltracker.Use.Kind.CLOSED
import com.zeph.goaltracker.Use.Kind.OPENED
import com.zeph.goaltracker.Use.Kind.SCREEN_OFF
import java.time.ZoneId
import java.time.ZonedDateTime
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

class LogicTest {
    private fun next(now: String, minutes: Int, weekdays: Boolean) =
        nextReminder(ZonedDateTime.parse(now), minutes, weekdays).toString()

    @Test fun reminderPicksTheNextAllowedDay() {
        val zone = "-05:00[America/New_York]"
        // December 29, 2026 is a Tuesday.
        assertEquals("2026-12-29T06:00$zone", next("2026-12-29T05:59$zone", 360, true))
        assertEquals("2026-12-30T06:00$zone", next("2026-12-29T06:00$zone", 360, true))
        // Friday after the reminder: Monday on weekdays only, otherwise Saturday.
        assertEquals("2027-01-04T06:00$zone", next("2027-01-01T07:00$zone", 360, true))
        assertEquals("2027-01-02T06:00$zone", next("2027-01-01T07:00$zone", 360, false))
    }

    @Test fun reminderKeepsItsClockTimeWhenClocksChange() {
        assertEquals(
            "2027-03-14T06:00-04:00[America/New_York]",
            next("2027-03-13T07:00-05:00[America/New_York]", 360, false),
        )
    }

    @Test fun screenTimeCountsOnlyOpenAppsWithinTheDay() {
        val log = listOf(
            Use(-50, "a", "x", OPENED), // open before midnight: counts from 0
            Use(100, "a", "x", CLOSED),
            Use(100, "home", "h", OPENED), // the home screen is skipped
            Use(150, "home", "h", CLOSED),
            Use(150, "b", "x", OPENED),
            Use(170, "b", "y", OPENED), // two screens at once count once
            Use(200, "b", "x", CLOSED),
            Use(250, "b", "z", SCREEN_OFF), // screen off closes everything
            Use(400, "c", "x", OPENED), // still open at the end: counts to 500
        )
        assertEquals(100L + 100L + 100L, openMillis(log, 0, 500, setOf("home")))
        assertEquals(0L, openMillis(emptyList(), 0, 500, emptySet()))
    }

    private val zone = ZoneId.of("America/New_York")
    private fun at(text: String) = ZonedDateTime.parse("$text-05:00[America/New_York]").toInstant().toEpochMilli()

    @Test fun reminderFollowsTheAlarm() {
        val night = at("2027-01-04T22:00")
        val alarm = at("2027-01-05T05:45")
        val remind = at("2027-01-05T05:55")
        val tomorrow = at("2027-01-06T05:45")
        assertEquals(remind, afterAlarm(night, 0, alarm, zone))
        // The alarm rings, so Android now reports tomorrow's. Today's reminder must survive.
        assertEquals(remind, afterAlarm(alarm + 5_000, remind, tomorrow, zone))
        // Snoozed until 5:54: the reminder moves too.
        assertEquals(at("2027-01-05T06:04"), afterAlarm(alarm + 5_000, remind, at("2027-01-05T05:54"), zone))
        // After it fires, the next one is tomorrow's.
        assertEquals(at("2027-01-06T05:55"), afterAlarm(remind + 1_000, remind, tomorrow, zone))
        // Moving the alarm the night before moves the reminder.
        assertEquals(at("2027-01-05T06:40"), afterAlarm(night, remind, at("2027-01-05T06:30"), zone))
        // A nap alarm isn't a morning, and no alarm means nothing to follow.
        assertEquals(null, afterAlarm(night, 0, at("2027-01-05T15:00"), zone))
        assertEquals(null, afterAlarm(night, 0, null, zone))
    }

    @Test fun onlyOldBackupsAreDeleted() {
        val days = (1..16).map { "morning-routine-backup-2027-01-%02d.json".format(it) }
        val others = listOf("taxes.json", "morning-routine-backup.json", "morning-routine-backup-2020-01-01.json.txt")
        assertEquals(
            listOf("morning-routine-backup-2027-01-02.json", "morning-routine-backup-2027-01-01.json"),
            oldBackups(others + days),
        )
        assertEquals(emptyList<String>(), oldBackups(others + days.take(14)))
    }

    @Test fun backupHasEveryCollection() {
        val docs = JSONObject()
            .put("habits/a", JSONObject().put("id", "a"))
            .put("days/d1", JSONObject().put("id", "d1").put("focus", "It’s \"done\""))
        val saved = JSONObject(backupText(docs))
        assertEquals("a", saved.getJSONArray("habits").getJSONObject(0).getString("id"))
        assertEquals("It’s \"done\"", saved.getJSONArray("days").getJSONObject(0).getString("focus"))
        assertEquals(0, saved.getJSONArray("goals").length())
    }
}
