package com.contentstudio.app.runtime

import kotlinx.coroutines.CancellationException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GalleryRefreshCancellationContractTest {

    @Test
    fun cancellationStopsLoadingWithoutPublishingAnOrdinaryRefreshError() {
        val current = GalleryRefreshState(
            loading = true,
            error = null,
            hasLoaded = true,
            lastSuccessAt = 1234L,
        )

        val next = galleryRefreshFailureState(
            current,
            CancellationException("screen left"),
        )

        assertFalse(next.loading)
        assertNull(next.error)
        assertTrue(next.hasLoaded)
        assertEquals(1234L, next.lastSuccessAt)
    }

    @Test
    fun ordinaryFailureStopsLoadingAndKeepsTheLastSuccessfulSnapshot() {
        val current = GalleryRefreshState(
            loading = true,
            error = null,
            hasLoaded = true,
            lastSuccessAt = 5678L,
        )

        val next = galleryRefreshFailureState(
            current,
            IllegalStateException("Bridge offline"),
        )

        assertFalse(next.loading)
        assertEquals("Bridge offline", next.error)
        assertTrue(next.hasLoaded)
        assertEquals(5678L, next.lastSuccessAt)
    }

    @Test
    fun cancellationBeforeTheFirstSuccessfulLoadDoesNotInventGalleryData() {
        val current = GalleryRefreshState(loading = true)

        val next = galleryRefreshFailureState(
            current,
            CancellationException("screen disposed"),
        )

        assertFalse(next.loading)
        assertNull(next.error)
        assertFalse(next.hasLoaded)
        assertEquals(0L, next.lastSuccessAt)
    }
}
