package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import io.github.lokossayanis.kinguard.data.auth.Pairing
import io.github.lokossayanis.kinguard.data.settings.AppSettings
import io.github.lokossayanis.kinguard.data.settings.SettingsStore

class FakeSession(var current: Pairing? = Pairing("dev-1", "tok-1", "Victor")) : DeviceSession {
    var rejected = false
    override fun pairing(): Pairing? = current
    override fun onTokenRejected() {
        rejected = true
        current = null
    }
}

class FakeSettings(var value: AppSettings = AppSettings(language = "fr")) : SettingsStore {
    override suspend fun current(): AppSettings = value
    override suspend fun markSettingsSynced() { value = value.copy(settingsDirty = false) }
}
