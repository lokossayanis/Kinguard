package io.github.lokossayanis.kinguard.capture

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MessageParserTest {

    @Test fun `one-to-one WhatsApp message`() {
        val out = MessageParser.parse(styled(msg("Bonjour, je vous ai envoyé 50 000 F par erreur")), MonitoredApp.WHATSAPP)
        assertEquals(1, out.size)
        with(out.single()) {
            assertEquals("Koffi", senderName)
            assertNull(senderNumber)
            assertEquals("22997000000@s.whatsapp.net", conversationId)
            assertEquals(false, isGroup)
            assertNull(groupTitle)
            assertEquals(NOW, occurredAt)
        }
    }

    @Test fun `messages written by the phone owner are never captured`() {
        val out = MessageParser.parse(
            styled(msg("Qui est-ce ?", sender = null, fromOwner = true), msg("C'est Koffi")),
            MonitoredApp.WHATSAPP,
        )
        assertEquals(listOf("C'est Koffi"), out.map { it.text })
    }

    @Test fun `group chat keeps the group name and each sender`() {
        val out = MessageParser.parse(
            styled(
                msg("Bienvenue dans le groupe VIP", sender = "Admin"),
                msg("J'ai gagné 300 000 F aujourd'hui", sender = "+229 01 66 00 00 00"),
                title = "Crypto Gains VIP 💰",
                isGroup = true,
                pkg = "org.telegram.messenger",
            ),
            MonitoredApp.TELEGRAM,
        )
        assertEquals(2, out.size)
        assertTrue(out.all { it.isGroup && it.groupTitle == "Crypto Gains VIP 💰" })
        assertEquals("Admin", out[0].senderName)
        // A sender shown as a number is an unsaved contact: it goes to senderNumber.
        assertNull(out[1].senderName)
        assertEquals("+229 01 66 00 00 00", out[1].senderNumber)
    }

    @Test fun `unsaved contact title is treated as a number`() {
        val out = MessageParser.parse(plain("+229 01 97 00 00 00", "Renvoyez-moi l'argent svp"), MonitoredApp.SMS)
        assertNull(out.single().senderName)
        assertEquals("+229 01 97 00 00 00", out.single().senderNumber)
    }

    @Test fun `alphanumeric SMS sender stays a name`() {
        val out = MessageParser.parse(plain("MoMo", "Vous avez reçu 50000 FCFA"), MonitoredApp.SMS)
        assertEquals("MoMo", out.single().senderName)
    }

    @Test fun `sender number from a tel URI is kept`() {
        val out = MessageParser.parse(styled(msg("Salut", number = "+2290197000000"), pkg = "com.google.android.apps.messaging"), MonitoredApp.SMS)
        assertEquals("+2290197000000", out.single().senderNumber)
    }

    @Test fun `summaries, ongoing and empty notifications give nothing`() {
        val summary = styled(msg("x")).copy(isGroupSummary = true)
        val ongoing = styled(msg("x")).copy(isOngoing = true)
        assertTrue(MessageParser.parse(summary, MonitoredApp.WHATSAPP).isEmpty())
        assertTrue(MessageParser.parse(ongoing, MonitoredApp.WHATSAPP).isEmpty())
        assertTrue(MessageParser.parse(plain("WhatsApp", "3 new messages", "com.whatsapp"), MonitoredApp.WHATSAPP).isEmpty())
        assertTrue(MessageParser.parse(plain(null, "hello"), MonitoredApp.SMS).isEmpty())
        assertTrue(MessageParser.parse(styled(msg("   ")), MonitoredApp.WHATSAPP).isEmpty())
    }

    @Test fun `history older than 24 hours is ignored`() {
        val old = msg("vieux message", timestamp = NOW - MessageParser.MAX_AGE_MS - 1)
        val out = MessageParser.parse(styled(old, msg("nouveau")), MonitoredApp.WHATSAPP)
        assertEquals(listOf("nouveau"), out.map { it.text })
    }

    @Test fun `long texts are cut`() {
        val out = MessageParser.parse(styled(msg("a".repeat(10_000))), MonitoredApp.WHATSAPP)
        assertEquals(MessageParser.MAX_TEXT_LENGTH, out.single().text.length)
    }

    @Test fun `phone-like detection`() {
        assertTrue(MessageParser.isPhoneLike("+229 01 97 00 00 00"))
        assertTrue(MessageParser.isPhoneLike("0197000000"))
        assertTrue(MessageParser.isPhoneLike("‪+234 803 123 4567‬"))
        assertEquals(false, MessageParser.isPhoneLike("MoMo"))
        assertEquals(false, MessageParser.isPhoneLike("Koffi 2"))
        assertEquals(false, MessageParser.isPhoneLike("1234"))
    }
}
