package io.github.lokossayanis.kinguard.data.settings

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import io.github.lokossayanis.kinguard.capture.MonitoredApp
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

data class TrustedPerson(val name: String, val phone: String)

data class AppSettings(
    val countryCode: String = Country.DEFAULT.code,
    /** "" = follow the phone, "en" or "fr". */
    val language: String = "",
    val trustedPerson: TrustedPerson? = null,
    val paused: Boolean = false,
    val disabledApps: Set<String> = emptySet(),
    /** Debug builds only: lets testers point the app at a laptop on the LAN. */
    val apiBaseUrlOverride: String? = null,
    val lastCapturedAt: Long? = null,
    val lastSentAt: Long? = null,
    val settingsDirty: Boolean = false,
) {
    val country: Country get() = Country.fromCode(countryCode)
    fun isEnabled(app: MonitoredApp): Boolean = app.id !in disabledApps
}

/** The part of the settings the upload pipeline reads and updates. */
interface SettingsStore {
    suspend fun current(): AppSettings
    suspend fun markCaptured(at: Long)
    suspend fun markSent(at: Long)
    suspend fun markSettingsSynced()
}

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "settings")

class SettingsRepository(private val context: Context) : SettingsStore {

    private object Keys {
        val COUNTRY = stringPreferencesKey("country")
        val LANGUAGE = stringPreferencesKey("language")
        val TRUSTED_NAME = stringPreferencesKey("trusted_name")
        val TRUSTED_PHONE = stringPreferencesKey("trusted_phone")
        val PAUSED = booleanPreferencesKey("paused")
        val DISABLED_APPS = stringSetPreferencesKey("disabled_apps")
        val API_BASE_URL = stringPreferencesKey("api_base_url_override")
        val LAST_CAPTURED = longPreferencesKey("last_captured_at")
        val LAST_SENT = longPreferencesKey("last_sent_at")
        val SETTINGS_DIRTY = booleanPreferencesKey("settings_dirty")
    }

    val settings: Flow<AppSettings> = context.dataStore.data.map { p ->
        val name = p[Keys.TRUSTED_NAME]
        val phone = p[Keys.TRUSTED_PHONE]
        AppSettings(
            countryCode = p[Keys.COUNTRY] ?: Country.DEFAULT.code,
            language = p[Keys.LANGUAGE] ?: "",
            trustedPerson = if (!name.isNullOrBlank() && !phone.isNullOrBlank()) TrustedPerson(name, phone) else null,
            paused = p[Keys.PAUSED] ?: false,
            disabledApps = p[Keys.DISABLED_APPS] ?: emptySet(),
            apiBaseUrlOverride = p[Keys.API_BASE_URL],
            lastCapturedAt = p[Keys.LAST_CAPTURED],
            lastSentAt = p[Keys.LAST_SENT],
            settingsDirty = p[Keys.SETTINGS_DIRTY] ?: false,
        )
    }

    override suspend fun current(): AppSettings = settings.first()

    suspend fun setCountry(code: String) = editSynced { it[Keys.COUNTRY] = code }

    suspend fun setLanguage(tag: String) = editSynced { it[Keys.LANGUAGE] = tag }

    suspend fun setTrustedPerson(person: TrustedPerson?) = editSynced {
        if (person == null) {
            it.remove(Keys.TRUSTED_NAME)
            it.remove(Keys.TRUSTED_PHONE)
        } else {
            it[Keys.TRUSTED_NAME] = person.name
            it[Keys.TRUSTED_PHONE] = person.phone
        }
    }

    suspend fun setPaused(paused: Boolean) = editSynced { it[Keys.PAUSED] = paused }

    suspend fun setAppEnabled(app: MonitoredApp, enabled: Boolean) = editSynced {
        val current = it[Keys.DISABLED_APPS] ?: emptySet()
        it[Keys.DISABLED_APPS] = if (enabled) current - app.id else current + app.id
    }

    suspend fun setApiBaseUrlOverride(url: String?) {
        context.dataStore.edit { if (url.isNullOrBlank()) it.remove(Keys.API_BASE_URL) else it[Keys.API_BASE_URL] = url.trim() }
    }

    override suspend fun markCaptured(at: Long) {
        context.dataStore.edit { it[Keys.LAST_CAPTURED] = at }
    }

    override suspend fun markSent(at: Long) {
        context.dataStore.edit { it[Keys.LAST_SENT] = at }
    }

    override suspend fun markSettingsSynced() {
        context.dataStore.edit { it[Keys.SETTINGS_DIRTY] = false }
    }

    /** Called after pairing: the new device must receive the current settings. */
    suspend fun markSettingsDirty() {
        context.dataStore.edit { it[Keys.SETTINGS_DIRTY] = true }
    }

    /** Unpairing wipes the per-device state but keeps the user's choices. */
    suspend fun clearDeviceState() {
        context.dataStore.edit {
            it.remove(Keys.LAST_CAPTURED)
            it.remove(Keys.LAST_SENT)
            it[Keys.SETTINGS_DIRTY] = true
        }
    }

    private suspend fun editSynced(block: (androidx.datastore.preferences.core.MutablePreferences) -> Unit) {
        context.dataStore.edit {
            block(it)
            it[Keys.SETTINGS_DIRTY] = true
        }
    }
}
