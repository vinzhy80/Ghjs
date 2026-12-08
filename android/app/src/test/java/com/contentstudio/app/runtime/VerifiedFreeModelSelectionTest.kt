package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class VerifiedFreeModelSelectionTest {
    @Test
    fun selectsOnlyExplicitlyVerifiedFreeModelsForRequestedProvider() {
        val models = listOf(
            VerifiedModel("gemini", "paid-model", "Paid Model", free = false),
            VerifiedModel("openrouter", "vendor/model:free", "OpenRouter Model", free = true),
            VerifiedModel("gemini", "gemini-4-flash", "Gemini Flash", free = true),
        )

        val selected = StudioRepository.StudioRepository.findVerifiedFreeModel(" GEMINI ", models)

        assertEquals("gemini-4-flash", selected?.id)
        assertEquals(true, selected?.free)
    }

    @Test
    fun unknownOrPaidOnlyModelsAreNeverSelectedAsFree() {
        val models = listOf(
            VerifiedModel("groq", "some-model", "Unknown price model"),
            VerifiedModel("cerebras", "trial-model", "Trial model", free = false),
        )

        assertNull(StudioRepository.findVerifiedFreeModel("groq", models))
        assertNull(StudioRepository.findVerifiedFreeModel("cerebras", models))
        assertNull(StudioRepository.findVerifiedFreeModel("missing-provider", models))
        assertNull(StudioRepository.findVerifiedFreeModel("", models))
    }

    @Test
    fun providerMatchIsExactAndDoesNotSelectAnotherProvidersFreeModel() {
        val models = listOf(
            VerifiedModel("openrouter", "vendor/model:free", "Free", free = true),
        )

        assertNull(StudioRepository.findVerifiedFreeModel("gemini", models))
        assertEquals("vendor/model:free", StudioRepository.findVerifiedFreeModel("openrouter", models)?.id)
    }
}
