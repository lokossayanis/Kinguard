package io.github.lokossayanis.kinguard.ui

import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.ContactsContract
import android.provider.Settings
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.appcompat.app.AppCompatActivity
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalConfiguration
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.lokossayanis.kinguard.BuildConfig
import io.github.lokossayanis.kinguard.capture.KinGuardNotificationListener
import io.github.lokossayanis.kinguard.capture.MonitoredApp
import io.github.lokossayanis.kinguard.ui.screens.AccessScreen
import io.github.lokossayanis.kinguard.ui.screens.CheckScreen
import io.github.lokossayanis.kinguard.ui.screens.HomeScreen
import io.github.lokossayanis.kinguard.ui.screens.PairingScreen
import io.github.lokossayanis.kinguard.ui.screens.PickedContact
import io.github.lokossayanis.kinguard.ui.screens.SettingsScreen
import io.github.lokossayanis.kinguard.ui.theme.KinGuardTheme

private enum class Screen { HOME, ACCESS, CHECK, SETTINGS }

class MainActivity : AppCompatActivity() {

    private val viewModel: MainViewModel by viewModels()

    /** Text shared to KinGuard from another app (ACTION_SEND). */
    private var sharedText by mutableStateOf<String?>(null)
    private var pickedContact by mutableStateOf<PickedContact?>(null)

    // Picking one phone number grants temporary read access to that row only: no READ_CONTACTS.
    private val pickPhone = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        result.data?.data?.let { uri -> pickedContact = readPickedPhone(uri) }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) handleShare(intent)

        setContent {
            KinGuardTheme {
                val state by viewModel.state.collectAsStateWithLifecycle()
                val pairState by viewModel.pairState.collectAsStateWithLifecycle()
                LifecycleResumeEffect(Unit) {
                    viewModel.refresh()
                    onPauseOrDispose { }
                }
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
        val initial = if (sharedText != null) Screen.CHECK else if (!state.notificationAccess) Screen.ACCESS else Screen.HOME
        var screen by rememberSaveable { mutableStateOf(initial) }
        // A new share while the app is open jumps to the check screen.
        LaunchedEffect(sharedText) { if (sharedText != null) screen = Screen.CHECK }
        BackHandler(enabled = screen != Screen.HOME) { screen = Screen.HOME }
        val french = LocalConfiguration.current.locales[0].language == "fr"

        when (screen) {
            Screen.HOME -> HomeScreen(
                state = state,
                onOpenAccess = { screen = Screen.ACCESS },
                onResume = { viewModel.setPaused(false) },
                onCheckMessage = { screen = Screen.CHECK },
                onOpenSettings = { screen = Screen.SETTINGS },
            )
            Screen.ACCESS -> AccessScreen(
                onOpenSettings = {
                    openNotificationAccessSettings()
                    screen = Screen.HOME
                },
                onNotNow = { screen = Screen.HOME },
                onBack = { screen = Screen.HOME },
            )
            Screen.CHECK -> CheckScreen(
                initialText = sharedText.orEmpty(),
                onSend = viewModel::sendManual,
                onBack = {
                    sharedText = null
                    screen = Screen.HOME
                },
            )
            Screen.SETTINGS -> SettingsScreen(
                state = state,
                french = french,
                versionName = BuildConfig.VERSION_NAME,
                serverUrl = state.settings.apiBaseUrlOverride?.takeIf { BuildConfig.DEBUG } ?: BuildConfig.DEFAULT_API_BASE_URL,
                installedApps = MonitoredApp.entries.filter { isInstalled(it) }.toSet(),
                pickedContact = pickedContact,
                onPickContact = ::launchContactPicker,
                onPickedContactConsumed = { pickedContact = null },
                onCountry = viewModel::setCountry,
                onLanguage = viewModel::setLanguage,
                onTrustedPerson = viewModel::setTrustedPerson,
                onPaused = viewModel::setPaused,
                onAppEnabled = viewModel::setAppEnabled,
                onOpenAccess = { screen = Screen.ACCESS },
                onUnpair = viewModel::unpair,
                onBack = { screen = Screen.HOME },
            )
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleShare(intent)
    }

    private fun handleShare(intent: Intent?) {
        if (intent?.action == Intent.ACTION_SEND && intent.type == "text/plain") {
            sharedText = intent.getStringExtra(Intent.EXTRA_TEXT)?.take(4_000)
        }
    }

    private fun openNotificationAccessSettings() {
        val component = ComponentName(this, KinGuardNotificationListener::class.java)
        val detail = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            Intent(Settings.ACTION_NOTIFICATION_LISTENER_DETAIL_SETTINGS)
                .putExtra(Settings.EXTRA_NOTIFICATION_LISTENER_COMPONENT_NAME, component.flattenToString())
        } else {
            null
        }
        val fallback = Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
        for (candidate in listOfNotNull(detail, fallback)) {
            try {
                startActivity(candidate)
                return
            } catch (e: ActivityNotFoundException) {
                // Some vendor builds miss the detail screen: try the list.
            }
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

    private fun isInstalled(app: MonitoredApp): Boolean = app.packages.any { isPackageInstalled(this, it) }

    private companion object {
        fun isPackageInstalled(context: Context, pkg: String): Boolean = try {
            context.packageManager.getPackageInfo(pkg, 0)
            true
        } catch (e: PackageManager.NameNotFoundException) {
            false
        }
    }
}
