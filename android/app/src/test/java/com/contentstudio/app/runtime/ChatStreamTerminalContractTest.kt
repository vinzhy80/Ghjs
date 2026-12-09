package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ChatStreamTerminalContractTest {

    @Test
    fun EOFWithoutDoneOrErrorEventIsReportedAsTruncated() {
        assertEquals(
            ChatStreamTerminalContract.incompleteEofError,
            ChatStreamTerminalContract.errorAtEof(terminalEventReceived = false),
        )
    }

    @Test
    fun ExplicitDoneOrErrorEventRemainsTerminal() {
        assertNull(ChatStreamTerminalContract.errorAtEof(terminalEventReceived = true))
    }
}
