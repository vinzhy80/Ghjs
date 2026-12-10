package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Test

class ShellCommandTest {
    @Test
    fun quotesWhitespaceAndShellMetacharactersAsOneArgument() {
        assertEquals("'/data/user/0/app files/archive.tar.gz'", shellQuotePosixArgument("/data/user/0/app files/archive.tar.gz"))
        assertEquals("'$(touch /tmp/not-run)'", shellQuotePosixArgument("$(touch /tmp/not-run)"))
    }

    @Test
    fun escapesEmbeddedSingleQuotes() {
        assertEquals("'it'\\''s safe'", shellQuotePosixArgument("it's safe"))
    }
}
