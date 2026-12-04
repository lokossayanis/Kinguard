package io.github.lokossayanis.kinguard.capture

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class FingerprintTest {
    private val m = captured("Bonjour", MonitoredApp.WHATSAPP)

    @Test fun `same message gives same fingerprint`() {
        assertEquals(Fingerprint.of(m), Fingerprint.of(m.copy()))
    }

    @Test fun `different time or text gives a different fingerprint`() {
        assertNotEquals(Fingerprint.of(m), Fingerprint.of(m.copy(occurredAt = m.occurredAt + 1)))
        assertNotEquals(Fingerprint.of(m), Fingerprint.of(m.copy(text = "Bonsoir")))
    }

    @Test fun `conversation key depends on the device salt and hides the chat id`() {
        val a = Fingerprint.conversationKey(ByteArray(32) { 1 }, "com.whatsapp", "22997000000@s.whatsapp.net")
        val b = Fingerprint.conversationKey(ByteArray(32) { 2 }, "com.whatsapp", "22997000000@s.whatsapp.net")
        assertEquals(64, a.length)
        assertNotEquals(a, b)
        assertEquals(a, Fingerprint.conversationKey(ByteArray(32) { 1 }, "com.whatsapp", "22997000000@s.whatsapp.net"))
        assertEquals(false, a.contains("22997"))
    }
}
