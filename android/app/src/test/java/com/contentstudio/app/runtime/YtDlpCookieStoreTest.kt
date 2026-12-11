package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class YtDlpCookieStoreTest {
    private val validCookies = listOf(
        "# Netscape HTTP Cookie File",
        ".youtube.com\tTRUE\t/\tTRUE\t1893456000\tLOGIN_INFO\tdummy-login",
        "#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t1893456000\tSAPISID\tdummy-http-only",
        ".google.com\tTRUE\t/\tTRUE\t1893456000\tSID\tdummy-google",
    ).joinToString("\n")

    @Test
    fun acceptsValidYoutubeNetscapeCookieFile() {
        assertEquals(3, YtDlpCookieStore.validateNetscapeCookieFileText(validCookies))
    }

    @Test
    fun rejectsGoogleOnlyCookiesWithoutYoutubeDomain() {
        val content = listOf(
            "# Netscape HTTP Cookie File",
            ".google.com\tTRUE\t/\tTRUE\t1893456000\tSID\tdummy",
        ).joinToString("\n")
        try {
            YtDlpCookieStore.validateNetscapeCookieFileText(content)
            fail("YouTube cookie domain is required")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("domain YouTube"))
        }
    }

    @Test
    fun rejectsMalformedCookieRowsWithoutEchoingValues() {
        val secret = "must-not-appear-in-error"
        val content = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t1\t$secret"
        try {
            YtDlpCookieStore.validateNetscapeCookieFileText(content)
            fail("Malformed row must be rejected")
        } catch (expected: IllegalArgumentException) {
            assertFalse(expected.message.orEmpty().contains(secret))
        }
    }

    @Test
    fun rejectsCookieFilesWithoutNetscapeHeader() {
        val content = ".youtube.com\tTRUE\t/\tTRUE\t1\tSID\tdummy"
        try {
            YtDlpCookieStore.validateNetscapeCookieFileText(content)
            fail("Netscape header is required")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("Netscape"))
        }
    }
}
