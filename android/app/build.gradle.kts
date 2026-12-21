import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
}

// Values that differ per machine or per environment come from (in order):
// a -P Gradle property, an environment variable, then android/local.properties.
// Nothing secret is ever written in this file.
val localProps = Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

fun config(name: String, env: String, default: String): String =
    (project.findProperty(name) as String?)
        ?: System.getenv(env)
        ?: localProps.getProperty(name)
        ?: default

// Release signing: android/keystore.properties (git-ignored), see android/README.md.
val keystoreProps = Properties().apply {
    val f = rootProject.file("keystore.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "io.github.lokossayanis.kinguard"
    // AndroidX Compose 1.13 requires compiling against Android 17 QPR1 (API 37.1).
    compileSdk {
        version = release(37) { minorApiLevel = 1 }
    }

    defaultConfig {
        // Final once uploaded to Google Play: "com.kinguard.app" is already taken by another app.
        applicationId = "io.github.lokossayanis.kinguard"
        minSdk = 26 // Android 8.0: covers low-end phones still common in West Africa.
        targetSdk = 36 // Google Play requirement for new apps since Aug 31, 2026.
        versionCode = config("kinguard.versionCode", "KINGUARD_VERSION_CODE", "1").toInt()
        versionName = "0.1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        // Page /privacy of the web app. Empty: the app shows no link to it.
        buildConfigField("String", "PRIVACY_URL", "\"${config("kinguard.privacyUrl", "KINGUARD_PRIVACY_URL", "")}\"")
    }

    signingConfigs {
        if (keystoreProps.getProperty("storeFile") != null) {
            create("release") {
                storeFile = rootProject.file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
            // 10.0.2.2 is the host machine seen from the Android emulator.
            buildConfigField(
                "String",
                "DEFAULT_API_BASE_URL",
                "\"${config("kinguard.apiBaseUrl.debug", "KINGUARD_API_BASE_URL_DEBUG", "http://10.0.2.2:8000")}\"",
            )
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            buildConfigField(
                "String",
                "DEFAULT_API_BASE_URL",
                "\"${config("kinguard.apiBaseUrl", "KINGUARD_API_BASE_URL", "https://api.kinguard.invalid")}\"",
            )
            signingConfigs.findByName("release")?.let { signingConfig = it }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    androidResources {
        generateLocaleConfig = true
    }

    packaging {
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }

    lint {
        abortOnError = true
        warningsAsErrors = false
    }
}

ksp {
    arg("room.generateKotlin", "true")
    // Committed: a future version of the database is tested against the one on phones.
    arg("room.schemaLocation", "$projectDir/schemas")
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    debugImplementation(libs.androidx.compose.ui.tooling)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)

    implementation(libs.androidx.work.runtime)
    implementation(libs.androidx.datastore.preferences)
    implementation(libs.play.services.location)

    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
}
