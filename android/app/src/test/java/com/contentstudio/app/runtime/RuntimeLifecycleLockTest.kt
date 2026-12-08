package com.contentstudio.app.runtime

import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RuntimeLifecycleLockTest {
    @Test
    fun concurrentLifecycleOperationsAreSerialized() {
        val firstEntered = CountDownLatch(1)
        val releaseFirst = CountDownLatch(1)
        val secondEntered = CountDownLatch(1)
        val secondRan = AtomicBoolean(false)

        val first = Thread {
            LinuxRuntimeManager.withRuntimeLifecycleLock {
                firstEntered.countDown()
                check(releaseFirst.await(3, TimeUnit.SECONDS))
            }
        }
        val second = Thread {
            LinuxRuntimeManager.withRuntimeLifecycleLock {
                secondRan.set(true)
                secondEntered.countDown()
            }
        }

        first.start()
        assertTrue("first operation should acquire the lifecycle lock", firstEntered.await(2, TimeUnit.SECONDS))
        second.start()
        assertFalse("second operation must wait while the first owns the lock", secondEntered.await(150, TimeUnit.MILLISECONDS))

        releaseFirst.countDown()
        assertTrue("second operation should continue after lock release", secondEntered.await(2, TimeUnit.SECONDS))
        first.join(2000)
        second.join(2000)
        assertTrue(secondRan.get())
    }
    @Test
    fun staleOrIntentionalWatchdogExitCannotRestartBridge() {
        assertTrue(
            LinuxRuntimeManager.shouldHandleBridgeExit(
                capturedGeneration = 7L,
                currentGeneration = 7L,
                intentionalShutdown = false,
                ownsCurrentProcess = true,
            )
        )
        assertFalse(
            LinuxRuntimeManager.shouldHandleBridgeExit(
                capturedGeneration = 6L,
                currentGeneration = 7L,
                intentionalShutdown = false,
                ownsCurrentProcess = false,
            )
        )
        assertFalse(
            LinuxRuntimeManager.shouldHandleBridgeExit(
                capturedGeneration = 7L,
                currentGeneration = 7L,
                intentionalShutdown = true,
                ownsCurrentProcess = true,
            )
        )
    }

}
