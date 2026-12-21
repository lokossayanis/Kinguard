package io.github.lokossayanis.kinguard.ui

import android.app.Application
import android.os.Build
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.os.LocaleListCompat
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import io.github.lokossayanis.kinguard.BuildConfig
import io.github.lokossayanis.kinguard.KinGuardApp
import io.github.lokossayanis.kinguard.data.SettingsSync.FlushOutcome
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.api.DeviceInfo
import io.github.lokossayanis.kinguard.data.api.PairRequest
import io.github.lokossayanis.kinguard.data.auth.Pairing
import io.github.lokossayanis.kinguard.data.settings.AppSettings
import io.github.lokossayanis.kinguard.data.settings.TrustedPerson
import io.github.lokossayanis.kinguard.sync.SyncWorker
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
    /** Set when the backend revoked this device, to explain why the pairing screen is back. */
    val revoked: Boolean = false,
)

sealed interface PairState {
    data object Idle : PairState
    data object Working : PairState
    data class Failed(val kind: ApiResult.Kind, val httpStatus: Int?) : PairState
}

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val container = (application as KinGuardApp).container

    private val revokedFlow = MutableStateFlow(false)
    private var unpairing = false

    private val _pairState = MutableStateFlow<PairState>(PairState.Idle)
    val pairState: StateFlow<PairState> = _pairState.asStateFlow()

    val state: StateFlow<UiState> = combine(
        container.credentials.state,
        container.settings.settings,
        revokedFlow,
    ) { pairing, settings, revoked ->
        UiState(loaded = true, pairing = pairing, settings = settings, revoked = revoked)
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), UiState())

    val defaultServerUrl: String = BuildConfig.DEFAULT_API_BASE_URL
    val isDebugBuild: Boolean = BuildConfig.DEBUG

    init {
        // The backend answered 401/403 during a sync: explain why the pairing screen is back.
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

    /** Stays on the phone: nothing to push. */
    fun acceptPlaces() {
        viewModelScope.launch { container.settings.acceptPlaces() }
    }

    private fun update(block: suspend () -> Unit) {
        viewModelScope.launch {
            block()
            flushInBackground()
        }
    }

    /** Pushes changed settings to the backend; retried by WorkManager when offline. */
    private fun flushInBackground() {
        container.appScope.launch {
            if (container.sync.flush() == FlushOutcome.RETRY_LATER) SyncWorker.schedule(getApplication())
        }
    }
}
