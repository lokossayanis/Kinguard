package io.github.lokossayanis.kinguard.capture

internal const val NOW = 1_764_590_400_000L // 2025-12-01T12:00:00Z

internal fun msg(
    text: String?,
    sender: String? = "Koffi",
    timestamp: Long = NOW,
    fromOwner: Boolean = false,
    number: String? = null,
) = StyledMessage(text = text, timestamp = timestamp, senderName = sender, senderNumber = number, isFromOwner = fromOwner)

internal fun styled(
    vararg messages: StyledMessage,
    pkg: String = "com.whatsapp",
    title: String? = "Koffi",
    isGroup: Boolean = false,
    shortcutId: String? = "22997000000@s.whatsapp.net",
) = NotificationSnapshot(
    packageName = pkg,
    postTime = NOW,
    isGroupSummary = false,
    isOngoing = false,
    title = title,
    text = messages.lastOrNull()?.text,
    shortcutId = shortcutId,
    conversation = StyledConversation(title = title, isGroup = isGroup, messages = messages.toList()),
)

internal fun plain(title: String?, text: String?, pkg: String = "com.google.android.apps.messaging") = NotificationSnapshot(
    packageName = pkg,
    postTime = NOW,
    isGroupSummary = false,
    isOngoing = false,
    title = title,
    text = text,
    shortcutId = null,
    conversation = null,
)

internal fun captured(text: String, app: MonitoredApp = MonitoredApp.SMS) = CapturedMessage(
    app = app,
    sourcePackage = app.packages.first(),
    conversationId = "conv",
    groupTitle = null,
    isGroup = false,
    senderName = "MoMo",
    senderNumber = null,
    text = text,
    occurredAt = NOW,
)
