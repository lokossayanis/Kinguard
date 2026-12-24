# KinGuard Android app

Native Android app (Kotlin, Jetpack Compose) for partner drivers and people at known risk: SOS and "I'm a witness" buttons, saved places, SMS fallback and position updates during an incident (see the [root README](../README.md)).

Done: pairing with a 6-digit code, settings synced to the backend, the emergency screens (#69), position, saved places, report queue and position updates (#71), consent screens (#73). Next: SMS fallback (#76, Shalom).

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
./gradlew :app:testDebugUnitTest     # unit tests (API client, queue, position updates, saved places)
./gradlew :app:lintDebug             # Android lint, fails the build on errors
./gradlew :app:assembleDebug         # app/build/outputs/apk/debug/app-debug.apk
./gradlew :app:installDebug          # install on a connected phone (USB debugging on)
```

CI (`.github/workflows/android.yml`) runs lint, unit tests and the debug build on every PR touching `android/`, and attaches the debug APK to the run.

## Try it with the backend

Run the backend with `KINGUARD_DEV_PAIRING_CODE=true` (see [backend/README.md](../backend/README.md)): its log prints a pairing code. On the pairing screen of a debug build, set the server address (emulator: `http://10.0.2.2:8000`; real phone on the same Wi-Fi: `http://<laptop IP>:8000`), type the code, tap **Connect**.

## Emergency screens (#69)

- **Home**: SOS (the person holding the phone needs help, `role: victim`) and **I'm a witness** (`role: witness`), the incident in progress on top, **My places**. A second tap on SOS while an incident is open opens it instead of sending a duplicate.
- **Report**: type (six big tiles), position found when the screen opens with its accuracy and source, warning above 300 m, **I'm at a saved place** (its position and directions are sent instead), optional landmark, **Send** pinned at the bottom, **Call SAMU 112** opens the dialer (no `CALL_PHONE`).
- **My places**: add (position taken where the person stands), edit, delete with confirmation.
- **Emergency in progress**: state in words, steps ticked, unit and ETA, number of reports, "Not sent yet: no network" while queued, whether the position is being sent, **I'm safe, close** (the alert stays with the responders).
- The location permission is never asked at start-up; coarse alone is accepted (see [Consent](#consent-73)).

The screens only talk to the interfaces of `emergency/Contracts.kt`, wired in `AppContainer.kt`.

## Position, saved places, report queue (#71)

| What | How | Where |
|---|---|---|
| One position | Fused Location Provider (GPS, Wi-Fi, cell towers), best within 20 s. Without Google Play services, or when it only knows the district (over 300 m), the platform GPS and network are asked too | `emergency/location/` |
| Accuracy and source | Sent with every position. The fused provider does not say where a position comes from: up to 50 m it is sent as `gps`, beyond as `network` | `Locations.kt` |
| Saved places | Room, private storage, out of backups. No code sends the list: only the place chosen in an alert leaves. Places from the first test builds are imported once | `RoomPlacesStore.kt` |
| Report queue | Written to disk **before** the first try, always the same `client_report_id`. Tried again by WorkManager as soon as the phone is online, app closed or not, and every 15 s while the incident screen is open. Dropped after 6 h: the screen then says the alert was not sent | `ReportOutbox.kt`, `sync/ReportWorker.kt` |
| Incident in progress | Kept on disk for 12 h: a killed process or a restarted phone still shows it | `PersistentIncidentTracker.kt` |
| Position updates | **Victim only**, only while the incident is open: foreground service with a notification and a **Stop sending** button, also on the incident screen | `emergency/live/` |

**Position updates, in detail.** One round every 30 s: read the state of the incident, then the position, and send it only if it says something new (moved out of the circle of doubt, or clearly more precise). Someone lying still indoors sends nothing, and a good position is never replaced by a vague one. It ends when the dispatcher closes or dismisses the incident, on **I'm safe**, on **Stop sending**, or after 3 h. The service starts only while the app is on screen: if Android kills it, it starts again when the app is opened, never by itself. Without the location permission nothing is followed and the SOS still works from a saved place.

**Cancelling.** An alert that has not left yet can be cancelled, and is then never sent. One already received stays with the responders.

**Tested on the emulator** (Android 15, local backend, minified build as on Play, Dec 20): SOS then 300 m driven with the screen off (new position received in 2 to 34 s, the length of one round), nothing sent while lying still, service gone once the dispatcher closes; SOS from a saved place in airplane mode, app killed, alert received 2 to 3 s after the network came back without opening the app, once; stop from the app and from the notification; alert cancelled before it left, never received; location refused twice; phone without Google Play services. **Not tested on a real phone yet:** battery savers of some brands (Tecno, Infinix, Xiaomi) may stop the service or delay the queue.

**For the SMS fallback (#76):** a report that could not leave is an `ActiveIncident` with `delivered = false`, and its body is in `ReportQueue`. Keep the same `client_report_id` if the SMS can carry it; otherwise call `ReportOutbox.cancel(reportId)` once the SMS is sent, so that the same report does not arrive twice.

## Consent (#73)

| Moment | What the person sees |
|---|---|
| Home, while location is not allowed | A card, then one page: what is read, when, who gets it, how long it is kept, how to take it back. Only then does Android ask |
| First SOS or witness report without it | The same in two sentences above **Allow location**: an emergency is no time for a page |
| Before the first saved place | One page: the list stays on the phone, only the chosen place leaves |
| When the position starts being sent | Android asks for notifications (13 and later), after the alert has left |

Refusing is one tap and closes nothing else. After two refusals Android shows no dialog any more: the button opens the app's settings. The texts match the web page `/privacy` and `docs/privacy.md`: change the three together. Set `kinguard.privacyUrl` (below) to show the link to the page, which Google Play requires inside the app.

## Privacy rules

- No `ACCESS_BACKGROUND_LOCATION`. `ACCESS_COARSE_LOCATION` is declared next to `ACCESS_FINE_LOCATION` because Android 12+ ignores a request for the precise one alone.
- Saved places, waiting reports and the incident in progress are in the app's private database, out of backups and device transfer. Disconnecting the phone deletes the last two.
- Device token: AES-256-GCM, key in the Android Keystore (`data/auth/DeviceCredentials.kt`).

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
| Precise location | Yes | Yes, with responders | App functionality | When the person sends an alert, and during their own open incident (victim only). Deleted after 30 days |
| Health info | Yes | Yes, with responders | App functionality | "I need help" with "injury" or "childbirth": the kind of emergency says something about health |
| Phone number (relative's) | Yes | No | App functionality | Used to send the alert link |
| Device or other IDs | Yes | No | App functionality | Device id from pairing |

Encrypted in transit: yes (HTTPS). Users can request deletion: yes (disconnect the phone; deletion on request). Saved places are not collected: they stay on the phone, except the one the person picks in an alert.

**Foreground service** (App content → Foreground service permissions): Play asks for the use of type **location** and a short video. Answer: user-initiated, the person sends an SOS and their position is updated until the emergency is closed; visible notification with a stop button.

## Configuration

| Gradle property | Env variable | Default | Used for |
|---|---|---|---|
| `kinguard.apiBaseUrl` | `KINGUARD_API_BASE_URL` | `https://api.kinguard.invalid` | Release backend URL |
| `kinguard.apiBaseUrl.debug` | `KINGUARD_API_BASE_URL_DEBUG` | `http://10.0.2.2:8000` | Debug default (editable on the pairing screen) |
| `kinguard.privacyUrl` | `KINGUARD_PRIVACY_URL` | empty (no link) | `https://<web app>/privacy`, linked from the consent pages and the settings |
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
  data/db/                               Room: saved places, waiting reports, incident in progress
  sync/                                  WorkManager: settings and reports waiting for the network
  emergency/                             model, contracts, report queue, incident tracker, saved places (tested)
  emergency/location/                    fused and platform position
  emergency/live/                        position updates of a victim, foreground service
  ui/                                    Compose screens: pairing, home, report, places, active incident, consent, settings
```

## Libraries

AndroidX (Core, AppCompat, Activity, Lifecycle, Compose BOM 2026.11.01 with Material 3, Room 2.8, WorkManager 2.12, DataStore 1.3), Google Play services location 21.4, OkHttp 5.5, kotlinx.serialization 1.13, kotlinx.coroutines 1.11; tests: JUnit 4, MockWebServer, coroutines-test. Build: Gradle 9.9.3, Android Gradle Plugin 9.5.3, Kotlin 2.4.21, KSP 2.3.14. All declared in the root README.
