package io.github.lokossayanis.kinguard.capture

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class MonitoredAppTest {
    private val own = "io.github.lokossayanis.kinguard"

    @Test fun `allow-listed messaging apps are recognized`() {
        assertEquals(MonitoredApp.WHATSAPP, MonitoredApp.resolve("com.whatsapp", null, own))
        assertEquals(MonitoredApp.WHATSAPP, MonitoredApp.resolve("com.whatsapp.w4b", null, own))
        assertEquals(MonitoredApp.TELEGRAM, MonitoredApp.resolve("org.telegram.messenger", null, own))
        assertEquals(MonitoredApp.MESSENGER, MonitoredApp.resolve("com.facebook.orca", null, own))
        assertEquals(MonitoredApp.SMS, MonitoredApp.resolve("com.google.android.apps.messaging", null, own))
    }

    @Test fun `the phone's default SMS app counts as SMS even if unknown`() {
        assertEquals(MonitoredApp.SMS, MonitoredApp.resolve("com.transsion.message", "com.transsion.message", own))
    }

    @Test fun `everything else is ignored, including KinGuard itself`() {
        assertNull(MonitoredApp.resolve("com.android.chrome", "com.google.android.apps.messaging", own))
        assertNull(MonitoredApp.resolve("com.mtn.momo", null, own))
        assertNull(MonitoredApp.resolve(own, own, own))
    }

    @Test fun `channels match the backend entity extractor`() {
        assertEquals("whatsapp_notification", MonitoredApp.WHATSAPP.channel)
        assertEquals("telegram_notification", MonitoredApp.TELEGRAM.channel)
        assertEquals("sms", MonitoredApp.SMS.channel)
    }
}
