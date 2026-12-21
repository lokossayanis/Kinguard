package io.github.lokossayanis.kinguard

import android.content.Context
import io.github.lokossayanis.kinguard.data.SettingsSync
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.auth.DeviceCredentials
import io.github.lokossayanis.kinguard.data.db.KinGuardDb
import io.github.lokossayanis.kinguard.data.settings.SettingsRepository
import io.github.lokossayanis.kinguard.emergency.DataStorePlaces
import io.github.lokossayanis.kinguard.emergency.IncidentTracker
import io.github.lokossayanis.kinguard.emergency.Locator
import io.github.lokossayanis.kinguard.emergency.PersistentIncidentTracker
import io.github.lokossayanis.kinguard.emergency.ReportOutbox
import io.github.lokossayanis.kinguard.emergency.RoomIncidentMemory
import io.github.lokossayanis.kinguard.emergency.RoomPlacesStore
import io.github.lokossayanis.kinguard.emergency.RoomReportQueue
import io.github.lokossayanis.kinguard.emergency.SavedPlacesStore
import io.github.lokossayanis.kinguard.emergency.live.PositionUpdates
import io.github.lokossayanis.kinguard.emergency.location.FusedLocator
import io.github.lokossayanis.kinguard.emergency.location.PlatformLocator
import io.github.lokossayanis.kinguard.sync.ReportWorker
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/** Manual dependency injection: one instance of each service for the whole process. */
class AppContainer(context: Context) {
    private val appContext = context.applicationContext

    /** Lives as long as the process; used for fire-and-forget writes. */
    val appScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    val settings = SettingsRepository(appContext)
    val credentials = DeviceCredentials(appContext)

    /** Server address: the debug override if a tester set one, else the build's default. */
    private val apiBaseUrl: StateFlow<String> = settings.settings
        .map { s -> s.apiBaseUrlOverride?.takeIf { BuildConfig.DEBUG && it.isNotBlank() } ?: BuildConfig.DEFAULT_API_BASE_URL }
        .stateIn(appScope, SharingStarted.Eagerly, BuildConfig.DEFAULT_API_BASE_URL)

    val api = ApiClient(baseUrl = { apiBaseUrl.value })

    val sync = SettingsSync(api, credentials, settings)

    // Emergency logic behind the screens (#71): they only see the interfaces.
    private val db = KinGuardDb.open(appContext)
    val locator: Locator = FusedLocator(appContext, PlatformLocator(appContext))
    val places: SavedPlacesStore = RoomPlacesStore(db.places(), DataStorePlaces(appContext))
    val tracker: IncidentTracker = PersistentIncidentTracker(api, credentials, RoomIncidentMemory(db.incident()), appScope)
    val outbox = ReportOutbox(
        api,
        credentials,
        RoomReportQueue(db.reports()),
        tracker,
        appScope,
        retryIn = { seconds -> ReportWorker.schedule(appContext, seconds) },
    )

    fun positionUpdates() = PositionUpdates(api, credentials, locator, tracker, flushReports = { outbox.flush() })

    init {
        // Disconnected by the person or by the server: the alerts of that account go too. The
        // saved places stay, they belong to the phone.
        appScope.launch {
            credentials.state.collect { pairing ->
                if (pairing == null) {
                    outbox.clear()
                    tracker.forget()
                }
            }
        }
    }
}
