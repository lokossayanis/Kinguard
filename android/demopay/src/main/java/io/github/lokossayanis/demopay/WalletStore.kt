package io.github.lokossayanis.demopay

import android.content.Context
import androidx.core.content.edit

/**
 * Keeps the fictional account across app restarts: the payment guard opens over DemoPay,
 * and a low-memory phone may kill DemoPay in the meantime.
 * One line per transfer: "counterpart|amount|in|millis". No real data, nothing to protect.
 */
class WalletStore(context: Context) {
    private val prefs = context.getSharedPreferences("demopay", Context.MODE_PRIVATE)

    fun load(nowMillis: Long): Wallet {
        if (!prefs.contains(KEY_BALANCE)) return Wallet.initial(nowMillis).also(::save)
        val history = prefs.getString(KEY_HISTORY, "").orEmpty()
            .lineSequence()
            .mapNotNull(::parse)
            .toList()
        return Wallet(prefs.getLong(KEY_BALANCE, 0), history)
    }

    fun save(wallet: Wallet) {
        val lines = wallet.history.joinToString("\n") {
            "${it.counterpart}|${it.amount}|${if (it.incoming) 1 else 0}|${it.atMillis}"
        }
        prefs.edit {
            putLong(KEY_BALANCE, wallet.balance)
            putString(KEY_HISTORY, lines)
        }
    }

    fun reset(nowMillis: Long): Wallet = Wallet.initial(nowMillis).also(::save)

    private fun parse(line: String): Transfer? {
        val parts = line.split('|')
        if (parts.size != 4) return null
        val amount = parts[1].toLongOrNull() ?: return null
        val at = parts[3].toLongOrNull() ?: return null
        return Transfer(parts[0], amount, parts[2] == "1", at)
    }

    private companion object {
        const val KEY_BALANCE = "balance"
        const val KEY_HISTORY = "history"
    }
}
