package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.assertThrows
import org.junit.Test

class BootstrapAptSecurityTest {

    @Test
    fun androidRuntimeDoesNotOverridePlatformDynamicLibrarySearchPath() {
        val filesDir = "/data/user/0/com.contentstudio.app/files"
        val prefix = "$filesDir/usr"
        val paths = BootstrapInstaller.Paths(
            filesDir = filesDir,
            prefixDir = prefix,
            homeDir = "$filesDir/home",
            tmpDir = "$prefix/tmp",
        )

        val environment = LinuxRuntimeManager.buildEnvironment(paths, context = null)

        assertFalse("Android must not globally prepend Termux libraries to the platform linker",
            environment.containsKey("LD_LIBRARY_PATH"))
        assertEquals("$prefix/lib/libtermux-exec.so", environment["LD_PRELOAD"])
    }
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
            packageNames = "ffmpeg libcurl libnghttp2 libnghttp3 libngtcp2 libssh2 openssl zlib",
            stageName = "_ffmpeg_stage",
            executables = listOf("ffmpeg", "ffprobe"),
        )

        assertTrue(command.contains("--download-only --reinstall ffmpeg libcurl libnghttp2 libnghttp3 libngtcp2 libssh2 openssl zlib"))
        assertTrue(command.contains("dpkg-deb -x"))
        assertTrue(command.contains("cp -af"))
        assertTrue(command.contains("$prefix/bin/ffmpeg"))
        assertTrue(command.contains("$prefix/bin/ffprobe"))
        assertTrue(command.contains("ldd \"$prefix/bin/ffmpeg\""))
        assertFalse(command.contains("apt-get install -y --no-install-recommends ffmpeg 2>&1"))
    }

    @Test
    fun executableVerificationPreservesLoaderErrorsAndDependencyDiagnostics() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val command = buildTermuxExecutableVerificationCommand(prefix, listOf("ffmpeg", "ffprobe"))

        assertTrue(command.contains("-version ||"))
        assertTrue(command.contains("Verifikasi executable gagal"))
        assertTrue(command.contains("ldd \"$prefix/bin/ffmpeg\""))
        assertTrue(command.contains("ldd \"$prefix/bin/ffprobe\""))
    }
    @Test
    fun rejectsUnsafeExecutableVerificationPaths() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        assertThrows(IllegalArgumentException::class.java) {
            buildTermuxExecutableVerificationCommand(prefix, listOf("../ffmpeg"))
        }
        assertThrows(IllegalArgumentException::class.java) {
            buildTermuxExecutableVerificationCommand("/tmp/unsafe;prefix", listOf("ffmpeg"))
        }
        assertThrows(IllegalArgumentException::class.java) {
            buildTermuxPackageExtractionCommand("/tmp/unsafe;prefix", "ffmpeg", "_stage", listOf("ffmpeg"))
        }
        assertThrows(IllegalArgumentException::class.java) {
            buildTermuxPrefixSymlinkRelocationCommand("/tmp/unsafe;prefix")
        }
        assertThrows(IllegalArgumentException::class.java) {
            buildTermuxExecutableVerificationCommand("/tmp/../unsafe", listOf("ffmpeg"))
        }
    }

    @Test
    fun remapsAbsoluteTermuxPackageSymlinksIntoTheAppPrivatePrefix() {
        val termuxPrefix = "/data/data/com.termux/files/usr"
        val appPrefix = "/data/user/0/com.contentstudio.app/files/usr"

        assertEquals(
            "$appPrefix/etc/tls/cert.pem",
            rewriteTermuxPrefixSymlinkTarget(
                "$termuxPrefix/etc/tls/cert.pem",
                termuxPrefix,
                appPrefix,
            ),
        )
        assertEquals(appPrefix, rewriteTermuxPrefixSymlinkTarget(termuxPrefix, termuxPrefix, appPrefix))
        assertEquals(null, rewriteTermuxPrefixSymlinkTarget("/system/etc/security/cacerts", termuxPrefix, appPrefix))
    }

    @Test
    fun rejectsParentTraversalInAbsoluteTermuxPackageSymlinkTargets() {
        val termuxPrefix = "/data/data/com.termux/files/usr"
        assertThrows(IllegalArgumentException::class.java) {
            rewriteTermuxPrefixSymlinkTarget(
                "$termuxPrefix/../../etc/passwd",
                termuxPrefix,
                "/data/user/0/com.contentstudio.app/files/usr",
            )
        }
    }

    @Test
    fun sharedSymlinkRelocationCommandRemapsOnlyTermuxPrefixTargets() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val command = buildTermuxPrefixSymlinkRelocationCommand(prefix)

        assertTrue(command.contains("find \"$prefix\" -type l -exec sh -c"))
        assertTrue(command.contains("readlink \"\$link\""))
        assertTrue(command.contains("ln -sfn \"\$app_prefix\$suffix\" \"\$link\""))
        assertTrue(command.contains("parent traversal"))
    }

    @Test
    fun packageExtractionRunsTheSharedSymlinkRelocationBeforeExecutableVerification() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val command = buildTermuxPackageExtractionCommand(
            prefix = prefix,
            packageNames = "ffmpeg",
            stageName = "_stage",
            executables = listOf("ffmpeg", "ffprobe"),
        )
        assertTrue(command.indexOf("find \"$prefix\" -type l") < command.indexOf("Verifikasi executable gagal"))
        assertTrue(command.contains("Diagnostik dependency ldd"))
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
    fun rewritesCloudflareTermuxMirrorToOfficialPrimaryHost() {
        val source = "deb https://packages-cf.termux.dev/apt/termux-main stable main\\n"

        assertEquals(
            "deb https://packages.termux.dev/apt/termux-main stable main\\n",
            rewriteBootstrapAptSources(source),
        )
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
