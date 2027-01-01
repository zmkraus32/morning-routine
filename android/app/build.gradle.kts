import java.util.Base64
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// The app shows the same page as the website. This copies it in at build time and swaps
// the website's part of the head for the link to the phone's storage.
val pageDir = layout.buildDirectory.dir("generated/page")
val makePage = tasks.register("makePage") {
    val source = rootProject.file("../index.html")
    val fonts = rootProject.file("../fonts.css")
    val bible = rootProject.file("../bible")
    inputs.files(source, fonts)
    inputs.dir(bible)
    outputs.dir(pageDir)
    doLast {
        val site = Regex("<!-- site:.*?<!-- /site -->", RegexOption.DOT_MATCHES_ALL)
        val html = source.readText()
        check(site.findAll(html).count() == 1) { "Expected one site section in index.html" }
        val local = "<link rel=\"stylesheet\" href=\"fonts.css\"><script src=\"native.js\"></script>"
        val out = pageDir.get().file("index.html").asFile
        out.parentFile.mkdirs()
        out.writeText(site.replace(html) { local })
        fonts.copyTo(out.resolveSibling("fonts.css"), overwrite = true)
        bible.copyRecursively(out.resolveSibling("bible"), overwrite = true)
    }
}

android {
    namespace = "com.zeph.goaltracker"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.zeph.goaltracker"
        minSdk = 28
        targetSdk = 36
        // Starts at 100 to stay above the builds from before this repo.
        versionCode = 100 + (System.getenv("GITHUB_RUN_NUMBER") ?: "0").toInt()
        versionName = "build ${System.getenv("GITHUB_RUN_NUMBER") ?: "test"}"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // Releases use one fixed key, kept in the repo's SIGNING_KEY secret, so each version installs
    // over the last and keeps its data. Without the secret, builds use a throwaway debug key.
    val signingKey = System.getenv("SIGNING_KEY").orEmpty()
    if (signingKey.isNotBlank()) {
        signingConfigs {
            create("personal") {
                val key = layout.buildDirectory.file("signing.keystore").get().asFile
                key.parentFile.mkdirs()
                key.writeBytes(Base64.getMimeDecoder().decode(signingKey))
                storeFile = key
                storePassword = "goaltracker"
                keyAlias = "personal"
                keyPassword = "goaltracker"
            }
        }
    }
    val signer = signingConfigs.getByName(if (signingKey.isNotBlank()) "personal" else "debug")
    buildTypes {
        debug { signingConfig = signer }
        release { signingConfig = signer }
    }

    sourceSets.getByName("main").assets.srcDir(pageDir)

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
}

tasks.named("preBuild") { dependsOn(makePage) }

dependencies {
    testImplementation("junit:junit:4.13.2")
    // The JVM has no org.json of its own, and Android's is only a stub in unit tests.
    testImplementation("org.json:json:20240303")
    androidTestImplementation("androidx.test.uiautomator:uiautomator:2.3.0")
    androidTestImplementation("androidx.test:core:1.7.0")
    androidTestImplementation("androidx.test:runner:1.7.0")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
}
