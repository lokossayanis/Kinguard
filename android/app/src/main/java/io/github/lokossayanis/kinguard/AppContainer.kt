package io.github.lokossayanis.kinguard

import android.content.Context
import io.github.lokossayanis.kinguard.data.SettingsSync
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.auth.DeviceCredentials
import io.github.lokossayanis.kinguard.data.settings.SettingsRepository
import io.github.lokossayanis.kinguard.emergency.IncidentTracker
import io.github.lokossayanis.kinguard.emergency.Locator
import io.github.lokossayanis.kinguard.emergency.ReportSender
import io.github.lokossayanis.kinguard.emergency.SavedPlacesStore
import io.github.lokossayanis.kinguard.emergency.interim.ApiIncidentTracker
import io.github.lokossayanis.kinguard.emergency.interim.DataStorePlacesStore
import io.github.lokossayanis.kinguard.emergency.interim.DirectReportSender
import io.github.lokossayanis.kinguard.emergency.interim.PlatformLocator
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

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

    // Emergency logic behind the screens (#69). Interim implementations until #71
    // (Raoul): replace them here, the screens only see the interfaces.
    val locator: Locator = PlatformLocator(appContext)
    val places: SavedPlacesStore = DataStorePlacesStore(appContext)
    val tracker: IncidentTracker = ApiIncidentTracker(api, credentials)
    val reports: ReportSender = DirectReportSender(api, credentials, appScope, tracker)
}
