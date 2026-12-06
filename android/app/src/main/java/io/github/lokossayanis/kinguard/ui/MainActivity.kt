package io.github.lokossayanis.kinguard.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.ContactsContract
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.appcompat.app.AppCompatActivity
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalConfiguration
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.lokossayanis.kinguard.BuildConfig
import io.github.lokossayanis.kinguard.ui.screens.HomeScreen
import io.github.lokossayanis.kinguard.ui.screens.PairingScreen
import io.github.lokossayanis.kinguard.ui.screens.PickedContact
import io.github.lokossayanis.kinguard.ui.screens.SettingsScreen
import io.github.lokossayanis.kinguard.ui.theme.KinGuardTheme

private enum class Screen { HOME, SETTINGS }

class MainActivity : AppCompatActivity() {

    private val viewModel: MainViewModel by viewModels()

    private var pickedContact by mutableStateOf<PickedContact?>(null)

    // Picking one phone number grants temporary read access to that row only: no READ_CONTACTS.
    private val pickPhone = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        result.data?.data?.let { uri -> pickedContact = readPickedPhone(uri) }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)

        setContent {
            KinGuardTheme {
                val state by viewModel.state.collectAsStateWithLifecycle()
                val pairState by viewModel.pairState.collectAsStateWithLifecycle()
                if (!state.loaded) return@KinGuardTheme

                if (state.pairing == null) {
                    PairingScreen(
                        pairState = pairState,
                        revoked = state.revoked,
                        showServerField = viewModel.isDebugBuild,
                        defaultServerUrl = viewModel.defaultServerUrl,
                        currentServerUrl = state.settings.apiBaseUrlOverride,
                        onPair = viewModel::pair,
                    )
                } else {
                    PairedApp(state)
                }
            }
        }
    }

    @Composable
    private fun PairedApp(state: UiState) {
        var screen by rememberSaveable { mutableStateOf(Screen.HOME) }
        BackHandler(enabled = screen != Screen.HOME) { screen = Screen.HOME }
        val french = LocalConfiguration.current.locales[0].language == "fr"

        when (screen) {
            Screen.HOME -> HomeScreen(
                state = state,
                onOpenSettings = { screen = Screen.SETTINGS },
            )
            Screen.SETTINGS -> SettingsScreen(
                state = state,
                french = french,
                versionName = BuildConfig.VERSION_NAME,
                serverUrl = state.settings.apiBaseUrlOverride?.takeIf { BuildConfig.DEBUG } ?: BuildConfig.DEFAULT_API_BASE_URL,
                pickedContact = pickedContact,
                onPickContact = ::launchContactPicker,
                onPickedContactConsumed = { pickedContact = null },
                onCountry = viewModel::setCountry,
                onLanguage = viewModel::setLanguage,
                onTrustedPerson = viewModel::setTrustedPerson,
                onUnpair = viewModel::unpair,
                onBack = { screen = Screen.HOME },
            )
        }
    }

    private fun launchContactPicker() {
        try {
            pickPhone.launch(Intent(Intent.ACTION_PICK, ContactsContract.CommonDataKinds.Phone.CONTENT_URI))
        } catch (e: ActivityNotFoundException) {
            // No contacts app: the user types the number.
        }
    }

    private fun readPickedPhone(uri: Uri): PickedContact? {
        val projection = arrayOf(
            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
            ContactsContract.CommonDataKinds.Phone.NUMBER,
        )
        return try {
            contentResolver.query(uri, projection, null, null, null)?.use { c ->
                if (!c.moveToFirst()) return null
                PickedContact(name = c.getString(0).orEmpty(), phone = c.getString(1).orEmpty())
            }
        } catch (e: SecurityException) {
            null
        }
    }
}
