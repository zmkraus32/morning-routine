package com.zeph.goaltracker

import com.zeph.goaltracker.Use.Kind.CLOSED
import com.zeph.goaltracker.Use.Kind.OPENED
import com.zeph.goaltracker.Use.Kind.SCREEN_OFF
import java.time.ZonedDateTime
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
}
