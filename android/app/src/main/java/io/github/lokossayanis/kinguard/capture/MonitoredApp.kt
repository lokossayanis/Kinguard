package io.github.lokossayanis.kinguard.capture

/**
 * The allow-list: KinGuard only reads notifications from these messaging apps.
 * Every other package is ignored before anything is read (#35).
 *
 * [channel] values match the backend entity extractor (backend/app/entities/senders.py).
 */
enum class MonitoredApp(
    val id: String,
    val displayName: String,
    val channel: String,
    val packages: Set<String>,
) {
    WHATSAPP("whatsapp", "WhatsApp", "whatsapp_notification", setOf("com.whatsapp", "com.whatsapp.w4b")),
    TELEGRAM("telegram", "Telegram", "telegram_notification", setOf("org.telegram.messenger", "org.telegram.messenger.web")),
    MESSENGER("messenger", "Messenger", "messenger_notification", setOf("com.facebook.orca")),
    SMS("sms", "SMS", "sms", KNOWN_SMS_APPS),
    ;

    companion object {
        /** Channel used for texts the user shares or pastes into KinGuard by hand. */
        const val MANUAL_CHANNEL = "manual_share"

        /**
         * Returns the monitored app for [packageName], or null if it is not allow-listed.
         * [defaultSmsPackage] is the phone's default SMS app (Tecno, Infinix and itel phones
         * ship their own), so SMS keep working whatever the brand.
         */
        fun resolve(packageName: String, defaultSmsPackage: String?, ownPackage: String): MonitoredApp? {
            if (packageName == ownPackage) return null
            entries.firstOrNull { packageName in it.packages }?.let { return it }
            if (defaultSmsPackage != null && packageName == defaultSmsPackage) return SMS
            return null
        }

        fun byId(id: String): MonitoredApp? = entries.firstOrNull { it.id == id }
    }
}

/** SMS apps we recognize even when they are not the default one. */
private val KNOWN_SMS_APPS = setOf(
    "com.google.android.apps.messaging", // Google Messages
    "com.samsung.android.messaging", // Samsung Messages
    "com.android.mms", // AOSP, Xiaomi
    "com.android.messaging", // AOSP
)
