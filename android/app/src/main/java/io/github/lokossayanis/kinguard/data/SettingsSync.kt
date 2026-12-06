package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.api.DeviceSettingsPayload
import io.github.lokossayanis.kinguard.data.api.TrustedPersonPayload
import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import io.github.lokossayanis.kinguard.data.settings.AppSettings
import io.github.lokossayanis.kinguard.data.settings.SettingsStore
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.util.Locale

/**
 * Pushes the user's settings (country, language, the relative to alert) to the backend
 * when they changed. Settings are saved locally first and marked dirty, so a change made
 * offline reaches the server on the next flush. The report queue (#71) will follow the
 * same pattern: write locally, then send.
 */
class SettingsSync(
    private val api: ApiClient,
    private val session: DeviceSession,
    private val settings: SettingsStore,
) {
    enum class FlushOutcome {
        DONE,
        /** Network or server problem: WorkManager retries later with backoff. */
        RETRY_LATER,
        NOT_PAIRED,
        /** The backend revoked this device: the user must pair again. */
        AUTH_LOST,
    }

    private val lock = Mutex()

    suspend fun flush(): FlushOutcome = lock.withLock {
        val pairing = session.pairing() ?: return FlushOutcome.NOT_PAIRED
        val current = settings.current()
        if (!current.settingsDirty) return FlushOutcome.DONE
        when (val r = api.updateSettings(pairing.token, current.toPayload())) {
            is ApiResult.Ok -> {
                settings.markSettingsSynced()
                FlushOutcome.DONE
            }
            is ApiResult.Failure -> when {
                r.kind == ApiResult.Kind.AUTH -> {
                    session.onTokenRejected()
                    FlushOutcome.AUTH_LOST
                }
                r.isRetryable -> FlushOutcome.RETRY_LATER
                // A rejected body will never pass as is: drop the flag, the next change resends.
                else -> {
                    settings.markSettingsSynced()
                    FlushOutcome.DONE
                }
            }
        }
    }
}

/** "" means "follow the phone"; the backend only knows "en" and "fr". */
fun AppSettings.effectiveLanguage(): String {
    val tag = language.ifEmpty { Locale.getDefault().language }
    return if (tag.startsWith("fr")) "fr" else "en"
}

fun AppSettings.toPayload(): DeviceSettingsPayload = DeviceSettingsPayload(
    country = countryCode,
    language = effectiveLanguage(),
    trustedPerson = trustedPerson?.let { TrustedPersonPayload(it.name, it.phone) },
)
