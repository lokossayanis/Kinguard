package io.github.lokossayanis.kinguard

import android.content.Context
import io.github.lokossayanis.kinguard.data.ItemRepository
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.auth.DeviceCredentials
import io.github.lokossayanis.kinguard.data.queue.KinGuardDatabase
import io.github.lokossayanis.kinguard.data.settings.SettingsRepository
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

    /** Lives as long as the process; used by the listener and for fire-and-forget writes. */
    val appScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    val settings = SettingsRepository(appContext)
    val credentials = DeviceCredentials(appContext)
    val database = KinGuardDatabase.create(appContext)

    /** Server address: the debug override if a tester set one, else the build's default. */
    private val apiBaseUrl: StateFlow<String> = settings.settings
        .map { s -> s.apiBaseUrlOverride?.takeIf { BuildConfig.DEBUG && it.isNotBlank() } ?: BuildConfig.DEFAULT_API_BASE_URL }
        .stateIn(appScope, SharingStarted.Eagerly, BuildConfig.DEFAULT_API_BASE_URL)

    val api = ApiClient(baseUrl = { apiBaseUrl.value })

    val items = ItemRepository(database.items(), api, credentials, settings)
}
