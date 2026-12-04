package io.github.lokossayanis.kinguard.capture

import io.github.lokossayanis.kinguard.capture.MessageFilter.Verdict
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MessageFilterTest {

    private fun verdict(text: String, app: MonitoredApp = MonitoredApp.SMS) = MessageFilter.apply(captured(text, app)).verdict

    @Test fun `verification codes received by SMS are dropped`() {
        assertEquals(Verdict.DROP_OTP, verdict("Votre code WhatsApp : 123-456. Ne le partagez avec personne."))
        assertEquals(Verdict.DROP_OTP, verdict("G-482913 is your Google verification code."))
        assertEquals(Verdict.DROP_OTP, verdict("Your OTP is 849201. Do not share it."))
        assertEquals(Verdict.DROP_OTP, verdict("Code de connexion: 5521"))
    }

    @Test fun `a scammer asking for the code is kept`() {
        assertEquals(Verdict.KEEP, verdict("Envoie-moi vite le code que tu viens de recevoir", MonitoredApp.WHATSAPP))
        assertEquals(Verdict.KEEP, verdict("Le code c'est 482913 renvoie le moi", MonitoredApp.WHATSAPP))
        assertEquals(Verdict.KEEP, verdict("Envoyez-moi le code reçu par SMS"))
    }

    @Test fun `mobile money SMS are never dropped, codes inside are masked`() {
        val fake = "Vous avez reçu 50000 FCFA de 2290166000000. Ref: 7845123690. Nouveau solde: 52500 FCFA"
        val result = MessageFilter.apply(captured(fake))
        assertEquals(Verdict.KEEP, result.verdict)
        assertEquals(fake, result.message!!.text) // transaction reference untouched

        val withdrawal = MessageFilter.apply(captured("Retrait de 20000 FCFA. Votre code de retrait : 4821"))
        assertEquals(Verdict.KEEP, withdrawal.verdict)
        assertEquals("Retrait de 20000 FCFA. Votre code de retrait : ••••", withdrawal.message!!.text)
    }

    @Test fun `noise is dropped`() {
        listOf(
            "📷 Photo", "🎤 Voice message (0:12)", "Message vocal (1:05)", "Sticker", "GIF",
            "Missed voice call", "Appel vocal manqué", "This message was deleted", "Ce message a été supprimé",
            "Checking for new messages", "5 new messages from 2 chats", "3 nouveaux messages",
            "Sensitive notification content hidden", "",
        ).forEach { assertEquals(it, Verdict.DROP_NOISE, verdict(it, MonitoredApp.WHATSAPP)) }
    }

    @Test fun `real messages are not noise`() {
        assertFalse(MessageFilter.isNoise("Photo du reçu de paiement ci-jointe, renvoie le reste"))
        assertFalse(MessageFilter.isNoise("Bonjour"))
        assertFalse(MessageFilter.isNoise("Contact moi sur Telegram"))
    }

    @Test fun `codes are only handled for SMS`() {
        assertFalse(MessageFilter.apply(captured("Your OTP is 849201", MonitoredApp.WHATSAPP)).verdict == Verdict.DROP_OTP)
        assertTrue(MessageFilter.isOneTimeCode("Your OTP is 849201"))
    }
}
