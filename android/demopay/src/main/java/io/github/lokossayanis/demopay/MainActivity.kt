package io.github.lokossayanis.demopay

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class MainActivity : ComponentActivity() {
    private val model: WalletViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            DemoPayTheme {
                val state by model.state.collectAsStateWithLifecycle()
                BackHandler(enabled = state.screen != Screen.Home) { model.back() }
                Scaffold { padding ->
                    Column(Modifier.fillMaxSize().padding(padding)) {
                        DemoBanner()
                        Content(state, model)
                    }
                }
            }
        }
    }
}

@Composable
private fun Content(state: UiState, model: WalletViewModel) {
    when (val screen = state.screen) {
        Screen.Home -> HomeScreen(
            wallet = state.wallet,
            onSend = { model.open(Screen.Send()) },
            onReset = model::reset,
        )
        is Screen.Send -> SendScreen(
            form = screen,
            onEdit = model::edit,
            onContinue = model::review,
            onCancel = { model.open(Screen.Home) },
        )
        is Screen.Confirm -> ConfirmScreen(screen, onConfirm = model::confirm, onBack = { model.back() })
        is Screen.Done -> DoneScreen(screen.transfer, state.wallet.balance, onHome = { model.open(Screen.Home) })
    }
}
