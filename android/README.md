# KinGuard Android app

Native Android app (Kotlin, Jetpack Compose). It reads the notifications of allow-listed messaging apps (WhatsApp, Telegram, Messenger, the SMS app), keeps the new incoming messages in an offline queue and sends them to the backend, where the case engine links them into one scam case file.

Issues: #34 (scaffold, pairing, settings, CI, Play internal testing) and #35 (capture). Next: #25 onboarding and #37 warning screen (Raoul with Victor).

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
./gradlew :app:testDebugUnitTest     # 41 unit tests (parser, filters, queue, API client)
./gradlew :app:lintDebug             # Android lint, fails the build on errors
./gradlew :app:assembleDebug         # app/build/outputs/apk/debug/app-debug.apk
./gradlew :app:installDebug          # install on a connected phone (USB debugging on)
```

CI (`.github/workflows/android.yml`) runs lint, unit tests and the debug build on every PR touching `android/`, and attaches the debug APK to the run.

## Try it end to end without the real backend

`tools/mock_backend.py` implements [docs/api/android-api.md](../docs/api/android-api.md) in memory (test only).

```bash
python3 android/tools/mock_backend.py          # prints a 6-digit pairing code
```

1. Install the debug APK. On the pairing screen, set the server address:
   - emulator: `http://10.0.2.2:8000` (default)
   - real phone on the same Wi-Fi as the laptop: `http://<laptop IP>:8000` (`ip addr` / `ipconfig`)
2. Type the code printed by the mock, tap **Connect**.
3. Grant notification access when asked.
4. Send the phone a WhatsApp message or an SMS from another phone. The mock prints `[item] … <sender> 'text'` within a few seconds.
   On the emulator, SMS can be faked: `adb emu sms send +22997000000 "Je vous ai envoyé 50000 F par erreur, renvoyez svp"`.
5. Without notification access: share any text to KinGuard (Share → KinGuard) or use **Check a message**.

> Debug builds installed outside Google Play: Android 13+ greys out the notification access switch ("restricted setting"). Open **App info → ⋮ → Allow restricted settings**, then try again. Builds from the Play internal testing track do not have this problem.

## How capture works

```
Notification posted
  → KinGuardNotificationListener      allow-list check on the package name only (MonitoredApp)
  → NotificationReader                copies title/text/MessagingStyle into a plain snapshot
  → MessageParser                     incoming messages only, ≤ 24 h old, ≤ 4,000 chars
  → MessageFilter                     drops SMS one-time codes and noise, masks codes in mobile money SMS
  → ItemRepository.enqueue            Room queue, deduplicated by fingerprint
  → ItemRepository.flush              POST /items now; on failure UploadWorker retries (WorkManager)
```

- **Allow-list** (`capture/MonitoredApp.kt`): WhatsApp, WhatsApp Business, Telegram, Messenger, the phone's default SMS app plus Google/Samsung/AOSP Messages. Every other notification is dropped on the package name before anything is read. Each app can be turned off in Settings.
- **Never read or sent:** the user's own messages, contacts, media, calls, other apps' notifications. Notifications of KinGuard itself are ignored.
- **One-time codes:** an SMS with a code keyword ("code", "OTP", "mot de passe"…) and a 4 to 8 digit token is dropped, unless it is about money: then only the code is masked (`••••`), because a fake "you received 50 000 FCFA" SMS triggers the fast path. Android 15+ already hides most OTPs from notification listeners. A WhatsApp message *asking* for a code is kept: it is the scam.
- **Duplicates:** messaging apps re-post the whole unread history on every new message; the SHA-256 fingerprint (package, chat, sender, time, text) keeps each message once.
- **Conversation key:** HMAC-SHA256 of the chat id with a random per-install salt. The backend can group a chat's messages without learning who it is with.
- **Offline:** items wait in the Room queue; the listener tries to send immediately, `UploadWorker` retries with exponential backoff once the network is back. Unsent items older than 3 days are dropped. After sending, the text and sender are wiped from the phone (only "WhatsApp, 2 min ago, checked" stays for the activity list).
- **Device token:** AES-256-GCM, key in the Android Keystore (`data/auth/DeviceCredentials.kt`). Backups and device transfer are disabled for app data.

### SMS: no `READ_SMS` permission (decision for #35)

Google Play only lets the **default SMS app** request SMS permissions. The exceptions ("Anti-SMS phishing", "Caller ID, spam detection", "SMS-based money management"…) require a Permissions Declaration Form, Play review, and for anti-phishing "a track record of significant protection for users", which a hackathon app does not have. They are also refused when there is an alternative ([Play policy](https://support.google.com/googleplay/android-developer/answer/10208820)).

So KinGuard reads SMS **through the notifications of the SMS app**, like WhatsApp and Telegram. Consequences:
- no SMS permission to justify, no declaration form, no rejection risk;
- SMS that arrive while the SMS app is open (no notification) are not seen;
- a muted conversation still posts a silent notification, which is read.

## Release build and Google Play internal testing (#34)

Play Protect blocks sideloaded apps that ask for notification access in several African countries, so testers install from the **internal testing** track.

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
| Messages (other in-app messages) | Yes | No | App functionality, fraud prevention and security | Text of incoming messages from allow-listed apps; deleted after analysis |
| Phone number (trusted person's) | Yes | No | App functionality | Used to send alerts |
| Device or other IDs | Yes | No | App functionality | Device id from pairing |

Encrypted in transit: yes (HTTPS). Users can request deletion: yes (disconnect the phone; deletion on request).

Notification access is not a Play "permission" to declare, but the store listing and the in-app explanation must say clearly what is read; the in-app screen (`AccessScreen`) does.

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
  capture/                               allow-list, notification reading, parsing, filtering (pure Kotlin, tested)
  data/api/                              HTTP client + wire models (docs/api/android-api.md)
  data/auth/                             device token in the Android Keystore
  data/queue/                            Room offline queue
  data/settings/                         DataStore settings, countries, phone normalization
  data/ItemRepository.kt                 enqueue + flush logic (tested with a fake DAO and MockWebServer)
  sync/UploadWorker.kt                   WorkManager retry path
  ui/                                    Compose screens: pairing, home/status, access explanation, manual check, settings
tools/mock_backend.py                    test-only backend
```

## Libraries

AndroidX (Core, AppCompat, Activity, Lifecycle, Compose BOM 2026.11.01 with Material 3, Room 2.8, WorkManager 2.12, DataStore 1.3), OkHttp 5.5, kotlinx.serialization 1.13, kotlinx.coroutines 1.11; tests: JUnit 4, MockWebServer, coroutines-test. Build: Gradle 9.9.3, Android Gradle Plugin 9.5.3, Kotlin 2.4.21, KSP 2.3.14. All declared in the root README.
