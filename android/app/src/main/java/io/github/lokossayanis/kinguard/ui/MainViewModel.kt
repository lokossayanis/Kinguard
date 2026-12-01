package io.github.lokossayanis.kinguard.ui

import android.app.Application
import android.content.Context
import android.os.Build
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.app.NotificationManagerCompat
import androidx.core.os.LocaleListCompat
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import io.github.lokossayanis.kinguard.BuildConfig
import io.github.lokossayanis.kinguard.KinGuardApp
import io.github.lokossayanis.kinguard.capture.MonitoredApp
import io.github.lokossayanis.kinguard.data.ItemRepository.FlushOutcome
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.api.DeviceInfo
import io.github.lokossayanis.kinguard.data.api.PairRequest
import io.github.lokossayanis.kinguard.data.auth.Pairing
import io.github.lokossayanis.kinguard.data.queue.ActivityRow
import io.github.lokossayanis.kinguard.data.settings.AppSettings
import io.github.lokossayanis.kinguard.data.settings.TrustedPerson
import io.github.lokossayanis.kinguard.sync.UploadWorker
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import java.util.Locale

data class UiState(
    val loaded: Boolean = false,
    val pairing: Pairing? = null,
    val settings: AppSettings = AppSettings(),
    val notificationAccess: Boolean = false,
    val pendingCount: Int = 0,
    val recent: List<ActivityRow> = emptyList(),
    /** Set when the backend revoked this device, to explain why the pairing screen is back. */
    val revoked: Boolean = false,
)

sealed interface PairState {
    data object Idle : PairState
    data object Working : PairState
    data class Failed(val kind: ApiResult.Kind, val httpStatus: Int?) : PairState
}

enum class ManualResult { SENT, QUEUED_OFFLINE, DUPLICATE }

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val container = (application as KinGuardApp).container
    private val dao = container.database.items()

    private val accessFlow = MutableStateFlow(hasNotificationAccess(application))
    private val revokedFlow = MutableStateFlow(false)
    private var unpairing = false

    private val _pairState = MutableStateFlow<PairState>(PairState.Idle)
    val pairState: StateFlow<PairState> = _pairState.asStateFlow()

    val state: StateFlow<UiState> = combine(
        combine(container.credentials.state, accessFlow, revokedFlow, ::Triple),
        container.settings.settings,
        dao.pendingCount(),
        dao.recent(RECENT_LIMIT),
    ) { (pairing, access, revoked), settings, pending, recent ->
        UiState(true, pairing, settings, access, pending, recent, revoked)
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), UiState())

    val defaultServerUrl: String = BuildConfig.DEFAULT_API_BASE_URL
    val isDebugBuild: Boolean = BuildConfig.DEBUG

    /** Called on every resume: the user may come back from the system settings. */
    fun refresh() {
        accessFlow.value = hasNotificationAccess(getApplication())
    }

    init {
        // The backend answered 401/403 during an upload: explain why the pairing screen is back.
        viewModelScope.launch {
            var wasPaired = container.credentials.state.value != null
            container.credentials.state.collect { pairing ->
                if (wasPaired && pairing == null && !unpairing) revokedFlow.value = true
                wasPaired = pairing != null
            }
        }
    }


    fun pair(code: String, serverUrl: String?) {
        val clean = code.filter { it.isDigit() }
        if (_pairState.value == PairState.Working) return
        _pairState.value = PairState.Working
        viewModelScope.launch {
            if (isDebugBuild) container.settings.setApiBaseUrlOverride(serverUrl?.takeIf { it != defaultServerUrl })
            val request = PairRequest(
                code = clean,
                device = DeviceInfo(
                    model = "${Build.MANUFACTURER} ${Build.MODEL}".take(64),
                    osVersion = Build.VERSION.SDK_INT,
                    appVersion = BuildConfig.VERSION_NAME,
                    locale = Locale.getDefault().toLanguageTag(),
                ),
            )
            when (val r = container.api.pair(request)) {
                is ApiResult.Ok -> {
                    val pairing = Pairing(r.value.deviceId, r.value.deviceToken, r.value.accountName)
                    container.credentials.save(pairing)
                    container.settings.markSettingsDirty()
                    revokedFlow.value = false
                    _pairState.value = PairState.Idle
                    flushInBackground()
                }
                is ApiResult.Failure -> _pairState.value = PairState.Failed(r.kind, r.httpStatus)
            }
        }
    }

    fun unpair() {
        val pairing = container.credentials.state.value ?: return
        viewModelScope.launch {
            unpairing = true
            // Best effort: the device is forgotten locally even if the server cannot be reached.
            container.api.unpair(pairing.token)
            container.credentials.clear()
            dao.deleteAll()
            container.settings.clearDeviceState()
            unpairing = false
        }
    }

    fun setCountry(code: String) = update { container.settings.setCountry(code) }

    fun setLanguage(tag: String) {
        update { container.settings.setLanguage(tag) }
        val locales = if (tag.isEmpty()) LocaleListCompat.getEmptyLocaleList() else LocaleListCompat.forLanguageTags(tag)
        AppCompatDelegate.setApplicationLocales(locales)
    }

    fun setTrustedPerson(person: TrustedPerson?) = update { container.settings.setTrustedPerson(person) }

    fun setPaused(paused: Boolean) = update { container.settings.setPaused(paused) }

    fun setAppEnabled(app: MonitoredApp, enabled: Boolean) = update { container.settings.setAppEnabled(app, enabled) }

    fun sendManual(text: String, fromApp: String, onResult: (ManualResult) -> Unit) {
        viewModelScope.launch {
            if (!container.items.enqueueManual(text, fromApp)) {
                onResult(ManualResult.DUPLICATE)
                return@launch
            }
            val outcome = container.items.flush()
            if (outcome == FlushOutcome.RETRY_LATER) UploadWorker.schedule(getApplication())
            onResult(if (outcome == FlushOutcome.DONE) ManualResult.SENT else ManualResult.QUEUED_OFFLINE)
            refresh()
        }
    }

    private fun update(block: suspend () -> Unit) {
        viewModelScope.launch {
            block()
            flushInBackground()
        }
    }

    /** Pushes changed settings (and anything queued) to the backend. */
    private fun flushInBackground() {
        container.appScope.launch {
            if (container.items.flush() == FlushOutcome.RETRY_LATER) UploadWorker.schedule(getApplication())
        }
    }

    companion object {
        private const val RECENT_LIMIT = 20

        fun hasNotificationAccess(context: Context): Boolean =
            NotificationManagerCompat.getEnabledListenerPackages(context).contains(context.packageName)
    }
}
