# KinGuard Android app

Native Android app (Kotlin, Jetpack Compose) for partner drivers and people at known risk: SOS and "I'm a witness" buttons, saved places, SMS fallback and position updates during an incident (see the [root README](../README.md)).

Today it holds the base kept from the anti-scam version: pairing with a 6-digit code, the device token in the Android Keystore, settings (country, language, the relative to alert) synced to the backend, the API client and the theme. Next: #69 screens (Victor), #71 position, saved places and the report queue (Raoul), #76 SMS fallback (Shalom).

## Requirements

- JDK 17 or 21 (`java -version`)
- Android SDK with platform **API 37.1** (`platforms;android-37.1`). Android Studio installs it on first sync; from the command line:
  `sdkmanager "platforms;android-37.1"`
- `android/local.properties` with `sdk.dir=/path/to/Android/Sdk` (Android Studio writes it)

| | Value | Why |
|---|---|---|
| `minSdk` | 26 (Android 8.0) | Low-end phones still common in West Africa |
| `targetSdk` | 36 (Android 16) | Google Play requirement for new apps since Aug 31, 2026 |
| `compileSdk` | 37.1 | Required by Compose 1.13 |
| `applicationId` | `io.github.lokossayanis.kinguard` (debug: `.debug` suffix) | `com.kinguard.app` is taken on Play. **Final once uploaded to Play.** |

## Build, test, install

```bash
cd android
./gradlew :app:testDebugUnitTest     # unit tests (API client, settings sync, phone numbers)
./gradlew :app:lintDebug             # Android lint, fails the build on errors
./gradlew :app:assembleDebug         # app/build/outputs/apk/debug/app-debug.apk
./gradlew :app:installDebug          # install on a connected phone (USB debugging on)
```

CI (`.github/workflows/android.yml`) runs lint, unit tests and the debug build on every PR touching `android/`, and attaches the debug APK to the run.

## Try it with the backend

Run the backend with `KINGUARD_DEV_PAIRING_CODE=true` (see [backend/README.md](../backend/README.md)): its log prints a pairing code. On the pairing screen of a debug build, set the server address (emulator: `http://10.0.2.2:8000`; real phone on the same Wi-Fi: `http://<laptop IP>:8000`), type the code, tap **Connect**.

## Privacy rules for what comes next

- Location: `ACCESS_FINE_LOCATION` only, read when the person sends an alert; a foreground service sends updates only while an incident is open. Never background location outside an incident.
- Saved places stay on the phone (local storage) and leave it only inside a report.
- Room and WorkManager stay in the build for the offline report queue (#71).
- Device token: AES-256-GCM, key in the Android Keystore (`data/auth/DeviceCredentials.kt`). Backups and device transfer are disabled for app data.

## Release build and Google Play internal testing (#34)

Testers install from the **internal testing** track: no sideloading warnings, and updates arrive through the Play Store.

### One-time setup (Victor)

1. **Developer account:** [play.google.com/console/signup](https://play.google.com/console/signup), "Yourself" (personal account), $25 one-time fee, identity verification (ID + phone). Verification can take a few days: start it now.
   Personal accounts created after Nov 13, 2023 must run a **closed test with 12 testers for 14 days** before going to production. Internal testing has no such requirement and is all we need for the hackathon.
2. **Create the app:** name "KinGuard", default language English (United States), App, Free.
3. **Upload key** (stays outside the repo):
   ```bash
   keytool -genkeypair -v -keystore ../../kinguard-upload.jks -alias upload \
     -keyalg RSA -keysize 4096 -validity 10000
   cp keystore.properties.example keystore.properties   # then fill in the passwords
   ```
   Keep the `.jks` and its passwords in a password manager. Play App Signing holds the real app signing key; if the upload key is lost, Play support can reset it.
4. **Build the bundle:**
   ```bash
   ./gradlew :app:bundleRelease -Pkinguard.apiBaseUrl=https://<deployed backend>
   # app/build/outputs/bundle/release/app-release.aab
   ```
   Increase `-Pkinguard.versionCode=N` for each new upload (Play refuses a versionCode it has already seen).
5. **Play Console → Testing → Internal testing → Create new release:** accept Play App Signing, upload the `.aab`, release notes, **Save → Review → Start rollout**.
6. **Testers:** Internal testing → Testers → create an email list with the 5 team members' Google accounts → copy the **opt-in link** and share it in the group. Each tester opens the link, accepts, then installs from the Play Store.
7. **App content** (Policy → App content): Play Console lists these tasks on the dashboard and blocks a release until the ones it marks as required are done. Prepare them anyway, production needs all of them: privacy policy URL (a page in the repo or on the case page site is fine), app access (explain the pairing code and give a test code), ads: none, content rating questionnaire, target audience 18+, data safety form (see below).

### Data safety form: what to declare

| Data | Collected | Shared | Purpose | Notes |
|---|---|---|---|---|
| Precise location | Yes | Yes, with responders | App functionality | Only when the person sends an alert, and during an open incident |
| Phone number (relative's) | Yes | No | App functionality | Used to send the alert link |
| Device or other IDs | Yes | No | App functionality | Device id from pairing |

Encrypted in transit: yes (HTTPS). Users can request deletion: yes (disconnect the phone; deletion on request). Update this table when #71 lands.

## Configuration

| Gradle property | Env variable | Default | Used for |
|---|---|---|---|
| `kinguard.apiBaseUrl` | `KINGUARD_API_BASE_URL` | `https://api.kinguard.invalid` | Release backend URL |
| `kinguard.apiBaseUrl.debug` | `KINGUARD_API_BASE_URL_DEBUG` | `http://10.0.2.2:8000` | Debug default (editable on the pairing screen) |
| `kinguard.versionCode` | `KINGUARD_VERSION_CODE` | `1` | Play upload number |

Put personal values in `android/local.properties` (git-ignored), never in `build.gradle.kts`.

## Code map

```
app/src/main/java/io/github/lokossayanis/kinguard/
  KinGuardApp.kt, AppContainer.kt       app entry point, manual dependency injection
  data/api/                              HTTP client + wire models
  data/auth/                             device token in the Android Keystore
  data/settings/                         DataStore settings, countries, phone normalization
  data/SettingsSync.kt                   pushes changed settings (tested with MockWebServer)
  sync/SyncWorker.kt                     WorkManager retry path
  ui/                                    Compose screens: pairing, home, settings
```

## Libraries

AndroidX (Core, AppCompat, Activity, Lifecycle, Compose BOM 2026.11.01 with Material 3, Room 2.8, WorkManager 2.12, DataStore 1.3), OkHttp 5.5, kotlinx.serialization 1.13, kotlinx.coroutines 1.11; tests: JUnit 4, MockWebServer, coroutines-test. Build: Gradle 9.9.3, Android Gradle Plugin 9.5.3, Kotlin 2.4.21, KSP 2.3.14. All declared in the root README.
