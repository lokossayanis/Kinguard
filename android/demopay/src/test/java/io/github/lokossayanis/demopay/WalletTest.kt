package io.github.lokossayanis.demopay

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class WalletTest {
    private val start = Wallet.initial(nowMillis = 1_000_000_000L)

    @Test
    fun `sending moves money and adds the transfer on top`() {
        val r = start.send("01 96 00 00 22", "25 000", nowMillis = 2L) as Wallet.SendResult.Sent
        assertEquals(start.balance - 25_000, r.wallet.balance)
        assertEquals(Transfer("01 96 00 00 22", 25_000, incoming = false, atMillis = 2L), r.wallet.history.first())
        assertEquals(start.history.size + 1, r.wallet.history.size)
    }

    @Test
    fun `refuses what a real wallet would refuse`() {
        assertEquals(Wallet.SendResult.InvalidNumber, start.send("96 00 00 22", "1000", 0))
        assertEquals(Wallet.SendResult.InvalidAmount, start.send("0196000022", "50", 0))
        assertEquals(Wallet.SendResult.InvalidAmount, start.send("0196000022", "abc", 0))
        assertEquals(Wallet.SendResult.InsufficientFunds, Wallet(1_000, emptyList()).send("0196000022", "2000", 0))
    }

    @Test
    fun `benin numbers with or without country code`() {
        assertEquals("01 96 00 00 22", BeninNumber.display("+229 01 96 00 00 22"))
        assertEquals("01 96 00 00 22", BeninNumber.display("0196000022"))
        assertEquals("01 96 00 00 22", BeninNumber.display("229 0196000022"))
        assertNull(BeninNumber.display("+33 6 12 34 56 78"))
        assertNull(BeninNumber.display("97 00 00 22"))
    }

    @Test
    fun `amounts accept usual separators and stay in range`() {
        assertEquals(25_000L, Wallet.parseAmount("25.000"))
        assertEquals(25_000L, Wallet.parseAmount("25 000"))
        assertNull(Wallet.parseAmount("600000"))
        assertNull(Wallet.parseAmount(""))
    }

    @Test
    fun `fcfa format groups thousands`() {
        assertEquals("185 000 FCFA", formatFcfa(185_000))
        assertEquals("500 FCFA", formatFcfa(500))
        assertTrue(formatFcfa(1_250_000).startsWith("1 250 000"))
    }
}
