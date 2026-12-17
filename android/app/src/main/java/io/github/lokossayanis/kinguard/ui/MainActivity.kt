package io.github.lokossayanis.kinguard.ui

import android.Manifest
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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalConfiguration
import androidx.core.net.toUri
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.lokossayanis.kinguard.BuildConfig
import io.github.lokossayanis.kinguard.emergency.ReporterRole
import io.github.lokossayanis.kinguard.ui.screens.ActiveIncidentScreen
import io.github.lokossayanis.kinguard.ui.screens.HomeScreen
import io.github.lokossayanis.kinguard.ui.screens.PairingScreen
import io.github.lokossayanis.kinguard.ui.screens.PickedContact
import io.github.lokossayanis.kinguard.ui.screens.PlaceEditScreen
import io.github.lokossayanis.kinguard.ui.screens.PlacesScreen
import io.github.lokossayanis.kinguard.ui.screens.ReportScreen
import io.github.lokossayanis.kinguard.ui.screens.SettingsScreen
import io.github.lokossayanis.kinguard.ui.theme.KinGuardTheme

private enum class Screen { HOME, SETTINGS, REPORT, ACTIVE, PLACES, PLACE_EDIT }

/**
 * Emergency number shown on the call buttons: 112 is SAMU-BENIN in the ARCEP list of short
 * numbers (June 2026). 166 belongs to the Ministry of the Interior (police), see #60.
 */
private const val EMERGENCY_NUMBER = "112"


class MainActivity : AppCompatActivity() {

    private val viewModel: MainViewModel by viewModels()
    private val emergency: EmergencyViewModel by viewModels()

    /** What asked for the position: the report form or the place editor. */
    private var locationFor: Screen = Screen.REPORT

    // Asked when the position is first needed, never at start-up. Coarse alone is accepted.
    private val askLocation = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        if (locationFor == Screen.PLACE_EDIT) emergency.locateForPlace() else emergency.locateForReport()
    }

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
        val active by emergency.active.collectAsStateWithLifecycle()
        val form by emergency.form.collectAsStateWithLifecycle()
        val places by emergency.places.collectAsStateWithLifecycle()
        val placeForm by emergency.place.collectAsStateWithLifecycle()
        val french = LocalConfiguration.current.locales[0].language == "fr"

        val back = {
            screen = when (screen) {
                Screen.PLACE_EDIT -> Screen.PLACES
                else -> Screen.HOME
            }
        }
        BackHandler(enabled = screen != Screen.HOME, onBack = back)
        // The incident went away (closed here, or the process restarted): no empty screen.
        LaunchedEffect(screen, active) { if (screen == Screen.ACTIVE && active == null) screen = Screen.HOME }

        val report = { role: ReporterRole ->
            // An open incident first: a second tap on SOS must not send a duplicate.
            if (active?.state?.isOpen == true) {
                screen = Screen.ACTIVE
            } else {
                emergency.startReport(role)
                screen = Screen.REPORT
            }
        }

        when (screen) {
            Screen.HOME -> HomeScreen(
                state = state,
                active = active,
                onSos = { report(ReporterRole.VICTIM) },
                onWitness = { report(ReporterRole.WITNESS) },
                onOpenActive = { screen = Screen.ACTIVE },
                onOpenPlaces = { screen = Screen.PLACES },
                onOpenSettings = { screen = Screen.SETTINGS },
            )
            Screen.REPORT -> ReportScreen(
                form = form,
                places = places,
                onType = emergency::chooseType,
                onPlace = emergency::choosePlace,
                onLandmark = emergency::setLandmark,
                onAllowLocation = { requestLocation(Screen.REPORT) },
                onRetryLocation = emergency::locateForReport,
                onSend = { emergency.send { screen = Screen.ACTIVE } },
                onCall = ::dialEmergency,
                onBack = back,
            )
            Screen.ACTIVE -> active?.let { incident ->
                ActiveIncidentScreen(
                    incident = incident,
                    relativeName = state.settings.trustedPerson?.name,
                    onRefresh = emergency::refreshIncident,
                    onCall = ::dialEmergency,
                    onClose = {
                        emergency.endIncident()
                        screen = Screen.HOME
                    },
                    onBack = back,
                )
            }
            Screen.PLACES -> PlacesScreen(
                places = places,
                onAdd = {
                    emergency.editPlace(null)
                    screen = Screen.PLACE_EDIT
                },
                onEdit = {
                    emergency.editPlace(it)
                    screen = Screen.PLACE_EDIT
                },
                onDelete = { emergency.deletePlace(it.id) },
                onBack = back,
            )
            Screen.PLACE_EDIT -> PlaceEditScreen(
                form = placeForm,
                onLabel = emergency::setPlaceLabel,
                onNote = emergency::setPlaceNote,
                onLocate = emergency::locateForPlace,
                onAllowLocation = { requestLocation(Screen.PLACE_EDIT) },
                onSave = { emergency.savePlace { screen = Screen.PLACES } },
                onBack = back,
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
                onBack = back,
            )
        }
    }

    private fun requestLocation(from: Screen) {
        locationFor = from
        askLocation.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
    }

    /** Opens the dialer with the number typed: the person presses call. No CALL_PHONE permission. */
    private fun dialEmergency() {
        try {
            startActivity(Intent(Intent.ACTION_DIAL, "tel:$EMERGENCY_NUMBER".toUri()))
        } catch (e: ActivityNotFoundException) {
            // A tablet without telephony: nothing to open.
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
