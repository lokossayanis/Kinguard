package io.github.lokossayanis.demopay

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/** Which screen is shown, and what the user typed so far. */
sealed interface Screen {
    data object Home : Screen
    data class Send(val number: String = "", val amount: String = "", val error: SendError? = null) : Screen
    data class Confirm(val number: String, val amount: Long) : Screen
    data class Done(val transfer: Transfer) : Screen
}

enum class SendError { NUMBER, AMOUNT, FUNDS }

data class UiState(val wallet: Wallet, val screen: Screen = Screen.Home)

class WalletViewModel(app: Application) : AndroidViewModel(app) {
    private val store = WalletStore(app)
    private val _state = MutableStateFlow(UiState(store.load(now())))
    val state: StateFlow<UiState> = _state.asStateFlow()

    fun open(screen: Screen) = _state.update { it.copy(screen = screen) }

    fun edit(number: String, amount: String) = _state.update { s ->
        s.copy(screen = Screen.Send(number, amount))
    }

    /** Checks the form, then shows the confirmation: nothing moves before "Send now". */
    fun review() = _state.update { s ->
        val form = s.screen as? Screen.Send ?: return@update s
        val error = when (val r = s.wallet.send(form.number, form.amount, now())) {
            is Wallet.SendResult.Sent -> return@update s.copy(
                screen = Screen.Confirm(r.transfer.counterpart, r.transfer.amount),
            )
            Wallet.SendResult.InvalidNumber -> SendError.NUMBER
            Wallet.SendResult.InvalidAmount -> SendError.AMOUNT
            Wallet.SendResult.InsufficientFunds -> SendError.FUNDS
        }
        s.copy(screen = form.copy(error = error))
    }

    fun confirm() = _state.update { s ->
        val c = s.screen as? Screen.Confirm ?: return@update s
        val r = s.wallet.send(c.number, c.amount.toString(), now()) as? Wallet.SendResult.Sent
            ?: return@update s.copy(screen = Screen.Send(c.number, c.amount.toString(), SendError.FUNDS))
        store.save(r.wallet)
        UiState(r.wallet, Screen.Done(r.transfer))
    }

    /** Back to the start state of a take (#50: "included in the demo data reset"). */
    fun reset() = _state.update { UiState(store.reset(now())) }

    /** System back: one step back, or leave the app from home. Returns false to leave. */
    fun back(): Boolean {
        val s = _state.value
        val previous = when (val screen = s.screen) {
            Screen.Home -> return false
            is Screen.Send, is Screen.Done -> Screen.Home
            is Screen.Confirm -> Screen.Send(screen.number, screen.amount.toString())
        }
        open(previous)
        return true
    }

    private fun now() = System.currentTimeMillis()
}
