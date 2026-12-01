package io.github.lokossayanis.kinguard.capture

import android.app.Notification
import android.service.notification.StatusBarNotification
import androidx.core.app.NotificationCompat

/** The only place that touches the Android notification objects. */
object NotificationReader {

    fun snapshot(sbn: StatusBarNotification): NotificationSnapshot {
        val notification = sbn.notification
        val extras = notification.extras
        val style = NotificationCompat.MessagingStyle.extractMessagingStyleFromNotification(notification)

        val conversation = style?.let { s ->
            val owner = s.user
            StyledConversation(
                title = s.conversationTitle?.toString(),
                isGroup = s.isGroupConversation,
                messages = s.messages.map { m ->
                    val person = m.person
                    val fromOwner = person == null ||
                        (owner.key != null && person.key == owner.key) ||
                        (owner.key == null && person.name != null && person.name == owner.name)
                    StyledMessage(
                        text = m.text?.toString(),
                        timestamp = m.timestamp,
                        senderName = person?.name?.toString(),
                        senderNumber = person?.uri?.takeIf { it.startsWith("tel:") }?.removePrefix("tel:"),
                        isFromOwner = fromOwner,
                    )
                },
            )
        }

        return NotificationSnapshot(
            packageName = sbn.packageName,
            postTime = sbn.postTime,
            isGroupSummary = notification.flags and Notification.FLAG_GROUP_SUMMARY != 0,
            isOngoing = notification.flags and Notification.FLAG_ONGOING_EVENT != 0,
            title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString(),
            text = (extras.getCharSequence(Notification.EXTRA_BIG_TEXT) ?: extras.getCharSequence(Notification.EXTRA_TEXT))?.toString(),
            shortcutId = notification.shortcutId,
            conversation = conversation,
        )
    }
}
