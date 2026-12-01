package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import io.github.lokossayanis.kinguard.data.auth.Pairing
import io.github.lokossayanis.kinguard.data.queue.ActivityRow
import io.github.lokossayanis.kinguard.data.queue.ItemDao
import io.github.lokossayanis.kinguard.data.queue.ItemEntity
import io.github.lokossayanis.kinguard.data.queue.ItemStatus
import io.github.lokossayanis.kinguard.data.settings.AppSettings
import io.github.lokossayanis.kinguard.data.settings.SettingsStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

/** In-memory ItemDao with the same semantics as the Room queries. */
class FakeItemDao : ItemDao {
    val rows = MutableStateFlow<Map<String, ItemEntity>>(linkedMapOf())

    override suspend fun insert(item: ItemEntity): Long {
        val current = rows.value
        if (item.clientItemId in current || current.values.any { it.fingerprint == item.fingerprint }) return -1
        rows.value = LinkedHashMap(current).apply { put(item.clientItemId, item) }
        return current.size.toLong() + 1
    }

    override suspend fun pending(limit: Int): List<ItemEntity> =
        rows.value.values.filter { it.status == ItemStatus.PENDING }.sortedBy { it.capturedAt }.take(limit)

    private fun update(id: String, f: (ItemEntity) -> ItemEntity) {
        val current = rows.value[id] ?: return
        rows.value = LinkedHashMap(rows.value).apply { put(id, f(current)) }
    }

    override suspend fun markSent(id: String, at: Long) = update(id) {
        it.copy(status = ItemStatus.SENT, sentAt = at, text = null, senderName = null, senderNumber = null, groupTitle = null, lastError = null)
    }

    override suspend fun markRejected(id: String, error: String) = update(id) {
        it.copy(status = ItemStatus.REJECTED, text = null, senderName = null, senderNumber = null, groupTitle = null, lastError = error)
    }

    override suspend fun markAttemptFailed(id: String, error: String) = update(id) { it.copy(attempts = it.attempts + 1, lastError = error) }

    override fun pendingCount(): Flow<Int> = rows.map { m -> m.values.count { it.status == ItemStatus.PENDING } }

    override fun recent(limit: Int): Flow<List<ActivityRow>> = rows.map { m ->
        m.values.sortedByDescending { it.capturedAt }.take(limit).map { ActivityRow(it.clientItemId, it.channel, it.status, it.capturedAt, it.sentAt) }
    }

    override suspend fun deleteOlderThan(before: Long): Int {
        val keep = rows.value.filterValues { it.capturedAt >= before }
        val removed = rows.value.size - keep.size
        rows.value = LinkedHashMap(keep)
        return removed
    }

    override suspend fun deleteAll() {
        rows.value = linkedMapOf()
    }
}

class FakeSession(var current: Pairing? = Pairing("dev-1", "tok-1", "Victor")) : DeviceSession {
    var rejected = false
    override fun pairing(): Pairing? = current
    override fun conversationSalt(): ByteArray = ByteArray(32) { 7 }
    override fun onTokenRejected() {
        rejected = true
        current = null
    }
}

class FakeSettings(var value: AppSettings = AppSettings(language = "fr")) : SettingsStore {
    override suspend fun current(): AppSettings = value
    override suspend fun markCaptured(at: Long) { value = value.copy(lastCapturedAt = at) }
    override suspend fun markSent(at: Long) { value = value.copy(lastSentAt = at) }
    override suspend fun markSettingsSynced() { value = value.copy(settingsDirty = false) }
}
