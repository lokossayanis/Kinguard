package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.capture.CapturedMessage
import io.github.lokossayanis.kinguard.capture.Fingerprint
import io.github.lokossayanis.kinguard.capture.MonitoredApp
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.api.ConversationPayload
import io.github.lokossayanis.kinguard.data.api.DeviceSettingsPayload
import io.github.lokossayanis.kinguard.data.api.ItemPayload
import io.github.lokossayanis.kinguard.data.api.SenderPayload
import io.github.lokossayanis.kinguard.data.api.TrustedPersonPayload
import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import io.github.lokossayanis.kinguard.data.queue.ItemDao
import io.github.lokossayanis.kinguard.data.queue.ItemEntity
import io.github.lokossayanis.kinguard.data.settings.AppSettings
import io.github.lokossayanis.kinguard.data.settings.SettingsStore
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.time.Instant
import java.util.Locale
import java.util.UUID

/**
 * The offline queue: captured messages are written to the local database first, then sent
 * in capture order. A message is sent at most once per fingerprint, and the backend
 * deduplicates retries with the Idempotency-Key header.
 */
class ItemRepository(
    private val dao: ItemDao,
    private val api: ApiClient,
    private val session: DeviceSession,
    private val settings: SettingsStore,
    private val clock: () -> Long = System::currentTimeMillis,
    private val newId: () -> String = { UUID.randomUUID().toString() },
) {
    enum class FlushOutcome {
        /** Queue empty. */
        DONE,
        /** Network or server problem: WorkManager retries later with backoff. */
        RETRY_LATER,
        NOT_PAIRED,
        /** The backend revoked this device: the user must pair again. */
        AUTH_LOST,
    }

    private val flushLock = Mutex()

    /** @return true if the message was new and queued. */
    suspend fun enqueue(message: CapturedMessage): Boolean {
        val now = clock()
        val entity = ItemEntity(
            clientItemId = newId(),
            fingerprint = Fingerprint.of(message),
            channel = message.app.channel,
            sourceApp = message.sourcePackage,
            conversationKey = Fingerprint.conversationKey(session.conversationSalt(), message.sourcePackage, message.conversationId),
            groupTitle = message.groupTitle,
            isGroup = message.isGroup,
            senderName = message.senderName,
            senderNumber = message.senderNumber,
            text = message.text,
            occurredAt = message.occurredAt,
            capturedAt = now,
        )
        val inserted = dao.insert(entity) != -1L
        if (inserted) settings.markCaptured(now)
        return inserted
    }

    /**
     * A text the user shared or pasted by hand (works without notification access).
     * [fromApp] is what the user says it came from: a [MonitoredApp.id] or "other".
     */
    suspend fun enqueueManual(text: String, fromApp: String): Boolean {
        val now = clock()
        val id = newId()
        val entity = ItemEntity(
            clientItemId = id,
            fingerprint = Fingerprint.sha256Hex("manual\u001F$id"),
            channel = MonitoredApp.MANUAL_CHANNEL,
            sourceApp = MonitoredApp.byId(fromApp)?.id ?: "other",
            // Each shared text is its own conversation: the case engine links them by entities.
            conversationKey = Fingerprint.conversationKey(session.conversationSalt(), "manual", id),
            groupTitle = null,
            isGroup = false,
            senderName = null,
            senderNumber = null,
            text = text.trim().take(MAX_MANUAL_LENGTH),
            occurredAt = now,
            capturedAt = now,
        )
        val inserted = dao.insert(entity) != -1L
        if (inserted) settings.markCaptured(now)
        return inserted
    }

    suspend fun flush(): FlushOutcome = flushLock.withLock { flushLocked() }

    private suspend fun flushLocked(): FlushOutcome {
        val pairing = session.pairing() ?: return FlushOutcome.NOT_PAIRED
        val current = settings.current()
        dao.deleteOlderThan(clock() - RETENTION_MS)

        if (current.settingsDirty) {
            when (val r = api.updateSettings(pairing.token, current.toPayload())) {
                is ApiResult.Ok -> settings.markSettingsSynced()
                is ApiResult.Failure -> if (r.kind == ApiResult.Kind.AUTH) {
                    session.onTokenRejected()
                    return FlushOutcome.AUTH_LOST
                }
                // Other failures do not block messages: settings are retried on the next flush.
            }
        }

        while (true) {
            val batch = dao.pending(BATCH_SIZE)
            if (batch.isEmpty()) return FlushOutcome.DONE
            for (item in batch) {
                val payload = item.toPayload(current)
                if (payload == null) {
                    dao.markRejected(item.clientItemId, "empty")
                    continue
                }
                when (val r = api.sendItem(pairing.token, payload)) {
                    is ApiResult.Ok -> {
                        val now = clock()
                        dao.markSent(item.clientItemId, now)
                        settings.markSent(now)
                    }
                    is ApiResult.Failure -> when {
                        r.kind == ApiResult.Kind.AUTH -> {
                            session.onTokenRejected()
                            return FlushOutcome.AUTH_LOST
                        }
                        r.kind == ApiResult.Kind.REJECTED ->
                            dao.markRejected(item.clientItemId, r.errorCode ?: "http_${r.httpStatus}")
                        else -> {
                            dao.markAttemptFailed(item.clientItemId, r.errorCode ?: r.kind.name.lowercase(Locale.ROOT))
                            return FlushOutcome.RETRY_LATER
                        }
                    }
                }
            }
        }
    }

    private fun ItemEntity.toPayload(s: AppSettings): ItemPayload? {
        val body = text ?: return null
        return ItemPayload(
            clientItemId = clientItemId,
            channel = channel,
            sourceApp = sourceApp,
            conversation = ConversationPayload(key = conversationKey, isGroup = isGroup, title = groupTitle),
            sender = SenderPayload(name = senderName, number = senderNumber),
            text = body,
            occurredAt = Instant.ofEpochMilli(occurredAt).toString(),
            capturedAt = Instant.ofEpochMilli(capturedAt).toString(),
            country = s.countryCode,
            language = s.effectiveLanguage(),
        )
    }

    companion object {
        const val BATCH_SIZE = 25
        const val MAX_MANUAL_LENGTH = 4_000

        /** Unsent messages older than this are dropped: an alert would come too late anyway. */
        const val RETENTION_MS = 3L * 24 * 60 * 60 * 1000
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
    paused = paused,
    monitoredApps = MonitoredApp.entries.filter { isEnabled(it) }.map { it.id },
)
