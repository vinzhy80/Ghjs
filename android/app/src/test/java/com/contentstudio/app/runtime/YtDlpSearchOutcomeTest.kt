package com.contentstudio.app.runtime

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class YtDlpSearchOutcomeTest {
    private val botChallenge =
        "ERROR: [youtube] Sign in to confirm you are not a bot"

    @Test
    fun normalYtDlpBotChallengeIsReportedAsAnUpstreamLimitation() {
        assertTrue(isRecoverableYtDlpBotChallenge(1, botChallenge))
    }

    @Test
    fun modernYoutubeChallengeAskingToConfirmHumanIsAnUpstreamLimitation() {
        val modernChallenge =
            "ERROR: [youtube] Sign in to confirm you're human. This helps protect our community from bots."
        assertTrue(isRecoverableYtDlpBotChallenge(0, modernChallenge))
        assertTrue(isRecoverableYtDlpBotChallenge(1, modernChallenge))
    }

    @Test
    fun modernYoutubeChallengeWithSignalExitRemainsFatal() {
        val modernChallenge =
            "ERROR: [youtube] Sign in to confirm you're human. This helps protect our community from bots."
        assertFalse(isRecoverableYtDlpBotChallenge(134, modernChallenge))
    }

    @Test
    fun genericHumanVerificationMessageIsNotSilentlySkipped() {
        assertFalse(
            isRecoverableYtDlpBotChallenge(
                0,
                "Sign in to confirm you're human",
            ),
        )
    }

    @Test
    fun signalStyleExitCannotBeHiddenByBotChallengeText() {
        assertFalse(isRecoverableYtDlpBotChallenge(134, botChallenge))
    }

    @Test
    fun nativeAllocatorFailureCannotBeHiddenByBotChallengeText() {
        assertFalse(
            isRecoverableYtDlpBotChallenge(
                1,
                "$botChallenge\nScudo ERROR: corrupted chunk header",
            ),
        )
    }

    @Test
    fun unrelatedYtDlpFailureIsNotAnUpstreamBotChallenge() {
        assertFalse(
            isRecoverableYtDlpBotChallenge(
                1,
                "ERROR: unable to download webpage: connection reset",
            ),
        )
    }

    @Test
    fun swallowedProviderFailureWithEmptySearchResultIsAnUpstreamLimitation() {
        assertTrue(isRecoverableYtDlpBotChallenge(0, botChallenge))
    }

    @Test
    fun emptySearchWithoutBotChallengeIsNotAnEnvironmentSkip() {
        assertFalse(isRecoverableYtDlpBotChallenge(0, "[]"))
    }
}
