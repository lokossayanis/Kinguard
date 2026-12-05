package io.github.lokossayanis.demopay

/**
 * The fictional account: pure Kotlin, no Android, so the rules are unit-tested.
 * Amounts are whole FCFA (the currency has no cents in practice).
 */
data class Transfer(val counterpart: String, val amount: Long, val incoming: Boolean, val atMillis: Long)

data class Wallet(val balance: Long, val history: List<Transfer>) {

    sealed interface SendResult {
        data class Sent(val wallet: Wallet, val transfer: Transfer) : SendResult
        data object InvalidNumber : SendResult
        data object InvalidAmount : SendResult
        data object InsufficientFunds : SendResult
    }

    fun send(rawNumber: String, rawAmount: String, nowMillis: Long): SendResult {
        val number = BeninNumber.display(rawNumber) ?: return SendResult.InvalidNumber
        val amount = parseAmount(rawAmount) ?: return SendResult.InvalidAmount
        if (amount > balance) return SendResult.InsufficientFunds
        val transfer = Transfer(number, amount, incoming = false, atMillis = nowMillis)
        return SendResult.Sent(Wallet(balance - amount, listOf(transfer) + history), transfer)
    }

    companion object {
        const val MIN_AMOUNT = 100L
        const val MAX_AMOUNT = 500_000L

        /**
         * The state at the start of every take: the balance, and the small "earnings" the
         * task scam paid out at message 3 of the hero scenario (eval/scenarios/task_scam).
         */
        fun initial(nowMillis: Long): Wallet = Wallet(
            balance = 185_000,
            history = listOf(
                Transfer("01 96 00 00 31", 3_000, incoming = true, atMillis = nowMillis - 2 * DAY_MS),
                Transfer("01 96 00 00 41", 50_000, incoming = true, atMillis = nowMillis - 6 * DAY_MS),
            ),
        )

        /** "25000", "25 000", "25.000" → 25000; null outside [MIN_AMOUNT, MAX_AMOUNT]. */
        fun parseAmount(input: String): Long? {
            val digits = input.filterNot { it == ' ' || it == '.' || it == ' ' || it == ' ' }
            if (digits.isEmpty() || digits.length > 7 || !digits.all(Char::isDigit)) return null
            return digits.toLong().takeIf { it in MIN_AMOUNT..MAX_AMOUNT }
        }

        private const val DAY_MS = 86_400_000L
    }
}

/** Benin numbers since the 2024 migration: 10 digits starting with 01, optional +229. */
object BeninNumber {
    fun display(input: String): String? {
        var digits = input.filter(Char::isDigit)
        if (input.trim().startsWith("+229") || (digits.length == 13 && digits.startsWith("229"))) {
            digits = digits.removePrefix("229")
        }
        if (digits.length != 10 || !digits.startsWith("01")) return null
        return digits.chunked(2).joinToString(" ")
    }
}

/** "185 000 FCFA", with a thin space so the amount never wraps in the middle. */
fun formatFcfa(amount: Long): String {
    val grouped = amount.toString().reversed().chunked(3).joinToString(" ").reversed()
    return "$grouped FCFA"
}
