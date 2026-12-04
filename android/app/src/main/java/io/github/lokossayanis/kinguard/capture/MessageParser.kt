package io.github.lokossayanis.kinguard.capture

/**
 * Turns a notification snapshot into the incoming messages it carries.
 *
 * Messaging apps re-post the same notification with the whole unread history each time a
 * message arrives, so the parser returns every message it sees and the queue drops the ones
 * already captured (see [Fingerprint]).
 */
object MessageParser {

    /** Longer texts are cut: a scam message is short, and this bounds what leaves the phone. */
    const val MAX_TEXT_LENGTH = 4_000

    /** Ignore history older than this (notifications can carry days-old unread messages). */
    const val MAX_AGE_MS = 24L * 60 * 60 * 1000

    fun parse(snapshot: NotificationSnapshot, app: MonitoredApp): List<CapturedMessage> {
        if (snapshot.isGroupSummary || snapshot.isOngoing) return emptyList()

        val conversation = snapshot.conversation
        val parsed = if (conversation != null && conversation.messages.isNotEmpty()) {
            fromConversation(snapshot, conversation, app)
        } else {
            listOfNotNull(fromPlainNotification(snapshot, app))
        }
        return parsed.filter { snapshot.postTime - it.occurredAt <= MAX_AGE_MS }
    }

    private fun fromConversation(
        snapshot: NotificationSnapshot,
        conversation: StyledConversation,
        app: MonitoredApp,
    ): List<CapturedMessage> {
        val conversationId = snapshot.shortcutId?.takeIf { it.isNotBlank() }
            ?: conversation.title?.takeIf { it.isNotBlank() }
            ?: snapshot.title?.takeIf { it.isNotBlank() }
            ?: return emptyList()

        return conversation.messages.mapNotNull { message ->
            if (message.isFromOwner) return@mapNotNull null
            val text = message.text?.let(::cleanText)?.takeIf { it.isNotEmpty() } ?: return@mapNotNull null
            // In a one-to-one chat MessagingStyle may omit the sender: it is the conversation.
            val rawSender = message.senderName ?: if (!conversation.isGroup) (conversation.title ?: snapshot.title) else null
            val (name, number) = splitSender(rawSender, message.senderNumber)
            CapturedMessage(
                app = app,
                sourcePackage = snapshot.packageName,
                conversationId = conversationId,
                groupTitle = if (conversation.isGroup) conversation.title?.trim()?.takeIf { it.isNotEmpty() } else null,
                isGroup = conversation.isGroup,
                senderName = name,
                senderNumber = number,
                text = text,
                occurredAt = message.timestamp.takeIf { it > 0 } ?: snapshot.postTime,
            )
        }
    }

    private fun fromPlainNotification(snapshot: NotificationSnapshot, app: MonitoredApp): CapturedMessage? {
        val title = snapshot.title?.trim()?.takeIf { it.isNotEmpty() } ?: return null
        val text = snapshot.text?.let(::cleanText)?.takeIf { it.isNotEmpty() } ?: return null
        // "WhatsApp: 3 new messages" style summaries carry no sender.
        if (title.equals(app.displayName, ignoreCase = true)) return null
        val (name, number) = splitSender(title, null)
        return CapturedMessage(
            app = app,
            sourcePackage = snapshot.packageName,
            conversationId = snapshot.shortcutId?.takeIf { it.isNotBlank() } ?: title,
            groupTitle = null,
            isGroup = false,
            senderName = name,
            senderNumber = number,
            text = text,
            occurredAt = snapshot.postTime,
        )
    }

    /** A notification title that is a phone number is an unsaved contact: it is a number, not a name. */
    internal fun splitSender(name: String?, number: String?): Pair<String?, String?> {
        val cleanName = name?.trim()?.takeIf { it.isNotEmpty() }
        val cleanNumber = number?.trim()?.takeIf { it.isNotEmpty() }
        if (cleanName != null && cleanNumber == null && isPhoneLike(cleanName)) return null to cleanName
        return cleanName to cleanNumber
    }

    internal fun isPhoneLike(value: String): Boolean {
        val stripped = value.replace(Regex("[\\u200E\\u200F\\u202A-\\u202E]"), "").trim()
        if (!PHONE_LIKE.matches(stripped)) return false
        return stripped.count { it.isDigit() } in 6..15
    }

    internal fun cleanText(raw: String): String {
        val trimmed = raw.replace("\u0000", "").trim()
        return if (trimmed.length > MAX_TEXT_LENGTH) trimmed.substring(0, MAX_TEXT_LENGTH) else trimmed
    }

    private val PHONE_LIKE = Regex("^\\+?[0-9][0-9 ().\\-]{4,22}$")
}
