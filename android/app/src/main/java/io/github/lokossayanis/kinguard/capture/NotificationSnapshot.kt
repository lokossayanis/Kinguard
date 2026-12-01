package io.github.lokossayanis.kinguard.capture

/**
 * Plain copy of the fields KinGuard reads from a notification. Building it is the only
 * Android-specific step ([NotificationReader]); everything after it is pure Kotlin and
 * unit-tested ([MessageParser], [MessageFilter]).
 */
data class NotificationSnapshot(
    val packageName: String,
    val postTime: Long,
    val isGroupSummary: Boolean,
    val isOngoing: Boolean,
    val title: String?,
    val text: String?,
    /** Stable id of the conversation set by the messaging app (e.g. WhatsApp's chat id). */
    val shortcutId: String?,
    /** Present when the app uses MessagingStyle (WhatsApp, Telegram, Google Messages). */
    val conversation: StyledConversation?,
)

data class StyledConversation(
    val title: String?,
    val isGroup: Boolean,
    val messages: List<StyledMessage>,
)

data class StyledMessage(
    val text: String?,
    val timestamp: Long,
    /** Null when the phone's owner wrote it (MessagingStyle convention). */
    val senderName: String?,
    /** From the sender's `tel:` URI when the app provides one (some SMS apps do). */
    val senderNumber: String?,
    val isFromOwner: Boolean,
)

/** One incoming message, ready to be queued. */
data class CapturedMessage(
    val app: MonitoredApp,
    val sourcePackage: String,
    /** What identifies the conversation inside the messaging app, before hashing. */
    val conversationId: String,
    /** Group name for group chats only; never the contact name of a one-to-one chat. */
    val groupTitle: String?,
    val isGroup: Boolean,
    val senderName: String?,
    val senderNumber: String?,
    val text: String,
    val occurredAt: Long,
)
