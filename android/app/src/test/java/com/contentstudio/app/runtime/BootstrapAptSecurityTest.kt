package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.assertThrows
import org.junit.Test

class BootstrapAptSecurityTest {
    @Test
    fun generatedAptConfigIsScopedToAppPrefixAndDoesNotEnableInsecureRepositories() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val config = buildBootstrapAptConfig(prefix)

        assertTrue(config.contains("Dir::State \"$prefix/var/lib/apt/\";"))
        assertTrue(config.contains("Dir::State::status \"$prefix/var/lib/dpkg/status\";"))
        assertTrue(config.contains("Acquire::https::CAInfo \"$prefix/etc/tls/cert.pem\";"))
        assertTrue(config.contains("Acquire::https::Verify-Peer \"true\";"))
        assertTrue(config.contains("Acquire::https::Verify-Host \"true\";"))
        assertFalse(config.contains("AllowInsecureRepositories"))
        assertFalse(config.contains("AllowDowngradeToInsecureRepositories"))
    }

    @Test
    fun rewritesTermuxAptKeyShebangToTheAppPrivateShell() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val source = "#!/data/data/com.termux/files/usr/bin/sh\nexec apt-key-wrapper\n"

        assertEquals(
            "#!$prefix/bin/sh\nexec apt-key-wrapper\n",
            rewriteBootstrapShebang(source, prefix),
        )
    }

    @Test
    fun rewritesUsrBinEnvShebangToTheAppPrivatePrefix() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"

        assertEquals(
            "#!$prefix/bin/env python3\nprint('ok')\n",
            rewriteBootstrapShebang("#!/usr/bin/env python3\nprint('ok')\n", prefix),
        )
    }

    @Test
    fun leavesNonShebangContentUnchanged() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val source = "binary-or-data"

        assertEquals(source, rewriteBootstrapShebang(source, prefix))
    }

    @Test
    fun ffmpegPackageBootstrapDownloadsDependenciesAndVerifiesBothBinaries() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val command = buildTermuxPackageExtractionCommand(
            prefix = prefix,
            packageNames = "ffmpeg",
            stageName = "_ffmpeg_stage",
            executables = listOf("ffmpeg", "ffprobe"),
        )

        assertTrue(command.contains("--download-only --reinstall ffmpeg"))
        assertTrue(command.contains("dpkg-deb -x"))
        assertTrue(command.contains("cp -af"))
        assertTrue(command.contains("$prefix/bin/ffmpeg"))
        assertTrue(command.contains("$prefix/bin/ffprobe"))
        assertFalse(command.contains("apt-get install -y --no-install-recommends ffmpeg 2>&1"))
    }

    @Test
    fun packageBootstrapRejectsUnsafePackageAndExecutableNames() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        assertThrows(IllegalArgumentException::class.java) {
            buildTermuxPackageExtractionCommand(prefix, "ffmpeg; touch /tmp/pwned", "_stage", listOf("ffmpeg"))
        }
        assertThrows(IllegalArgumentException::class.java) {
            buildTermuxPackageExtractionCommand(prefix, "ffmpeg", "_stage", listOf("../ffmpeg"))
        }
    }

    @Test
    fun preservesHttpsWhileRewritingOnlyTheLegacyPackageNamespace() {
        val source = "deb https://packages.example/com.termux/apt stable main\n"
        val result = rewriteBootstrapAptSources(source)

        assertEquals("deb https://packages.example/com.contentstudio.app/apt stable main\n", result)
        assertFalse(result.contains("http://"))
    }

    @Test
    fun rejectsPlainHttpDebSources() {
        assertThrows(IllegalArgumentException::class.java) {
            rewriteBootstrapAptSources("deb http://mirror.example/termux stable main\n")
        }
    }

    @Test
    fun rejectsPlainHttpDebSourcesWithOptions() {
        assertThrows(IllegalArgumentException::class.java) {
            rewriteBootstrapAptSources("deb [arch=arm64] http://mirror.example/termux stable main\\n")
        }
    }

    @Test
    fun rejectsPlainHttpDeb822Sources() {
        assertThrows(IllegalArgumentException::class.java) {
            rewriteBootstrapAptSources("Types: deb\nURIs: http://mirror.example/termux\nSuites: stable\n")
        }
    }

    @Test
    fun rejectsTrustedYesSignatureBypass() {
        assertThrows(IllegalArgumentException::class.java) {
            rewriteBootstrapAptSources("deb [trusted=yes] https://mirror.example/termux stable main\n")
        }
    }
}
