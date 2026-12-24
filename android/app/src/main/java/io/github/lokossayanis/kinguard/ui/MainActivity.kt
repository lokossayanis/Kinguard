package io.github.lokossayanis.kinguard.ui

import android.Manifest
import android.content.ActivityNotFoundException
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
import androidx.core.net.toUri
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.lokossayanis.kinguard.BuildConfig
import io.github.lokossayanis.kinguard.emergency.ReporterRole
import io.github.lokossayanis.kinguard.emergency.live.LiveLocationService
import io.github.lokossayanis.kinguard.ui.screens.ActiveIncidentScreen
import io.github.lokossayanis.kinguard.ui.screens.Consent
import io.github.lokossayanis.kinguard.ui.screens.ConsentScreen
import io.github.lokossayanis.kinguard.ui.screens.HomeScreen
import io.github.lokossayanis.kinguard.ui.screens.PairingScreen
import io.github.lokossayanis.kinguard.ui.screens.PickedContact
import io.github.lokossayanis.kinguard.ui.screens.PlaceEditScreen
import io.github.lokossayanis.kinguard.ui.screens.PlacesScreen
import io.github.lokossayanis.kinguard.ui.screens.ReportScreen
import io.github.lokossayanis.kinguard.ui.screens.SettingsScreen
import io.github.lokossayanis.kinguard.ui.theme.KinGuardTheme

private enum class Screen { HOME, SETTINGS, REPORT, ACTIVE, PLACES, PLACE_EDIT, CONSENT_LOCATION, CONSENT_PLACES }

/**
 * Emergency number shown on the call buttons: 112 is SAMU-BENIN in the ARCEP list of short
 * numbers (June 2026). 166 belongs to the Ministry of the Interior (police), see #60.
 */
private const val EMERGENCY_NUMBER = "112"


class MainActivity : AppCompatActivity() {

    private val viewModel: MainViewModel by viewModels()
    private val emergency: EmergencyViewModel by viewModels()

    /** What asked for the position: it starts looking for it once allowed. */
    private var locationFor: Screen = Screen.REPORT

    private var locationAllowed by mutableStateOf(false)

    /** Refused for good: Android shows no dialog any more, only its settings can change it. */
    private var locationBlocked = false

    // Asked from the explanation on the home screen, or when the position is first needed:
    // never at start-up. Coarse alone is accepted.
    private val askLocation = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        locationAllowed = emergency.hasLocationPermission()
        locationBlocked = !locationAllowed && !shouldShowRequestPermissionRationale(Manifest.permission.ACCESS_FINE_LOCATION)
        when (locationFor) {
            Screen.PLACE_EDIT -> emergency.locateForPlace()
            Screen.REPORT -> emergency.locateForReport()
            else -> Unit
        }
    }

    // Refused: the position is still sent, the screen says so, Android lists the app as active.
    private val askNotifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) {}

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

    override fun onResume() {
        super.onResume()
        // The person may come back from the phone's settings with another answer.
        locationAllowed = emergency.hasLocationPermission()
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
                Screen.PLACE_EDIT, Screen.CONSENT_PLACES -> Screen.PLACES
                else -> Screen.HOME
            }
        }
        BackHandler(enabled = screen != Screen.HOME, onBack = back)
        // The incident went away (closed here, or the process restarted): no empty screen.
        LaunchedEffect(screen, active) { if (screen == Screen.ACTIVE && active == null) screen = Screen.HOME }

        // Here, with the app on screen, and nowhere else: Android refuses it in the background.
        // Also takes over again when the app is reopened after the process was killed.
        val sharing = active?.isSharing == true && locationAllowed
        LifecycleResumeEffect(sharing) {
            if (sharing) LiveLocationService.start(this@MainActivity)
            onPauseOrDispose {}
        }
        // The alert has left: asking now delays nothing. Once, not again at every rotation.
        var notificationsAsked by rememberSaveable { mutableStateOf(false) }
        LaunchedEffect(sharing) {
            if (sharing && !notificationsAsked) {
                notificationsAsked = true
                requestNotifications()
            }
        }

        val report = { role: ReporterRole ->
            // An open incident first: a second tap on SOS must not send a duplicate.
            if (active?.isRunning == true) {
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
                locationAllowed = locationAllowed,
                onSos = { report(ReporterRole.VICTIM) },
                onWitness = { report(ReporterRole.WITNESS) },
                onOpenActive = { screen = Screen.ACTIVE },
                onOpenPlaces = { screen = Screen.PLACES },
                onOpenSettings = { screen = Screen.SETTINGS },
                onOpenLocation = { screen = Screen.CONSENT_LOCATION },
            )
            Screen.CONSENT_LOCATION -> {
                ConsentScreen(
                    consent = Consent.LOCATION,
                    onAccept = { requestLocation(Screen.CONSENT_LOCATION) },
                    onReadMore = openPrivacy,
                    onBack = back,
                )
                LaunchedEffect(locationAllowed) { if (locationAllowed) screen = Screen.HOME }
            }
            Screen.CONSENT_PLACES -> ConsentScreen(
                consent = Consent.PLACES,
                onAccept = {
                    viewModel.acceptPlaces()
                    emergency.editPlace(null)
                    screen = Screen.PLACE_EDIT
                },
                onReadMore = openPrivacy,
                onBack = back,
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
                    locationAllowed = locationAllowed,
                    onAllowLocation = { requestLocation(Screen.ACTIVE) },
                    onShare = emergency::sharePosition,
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
                    if (state.settings.placesAccepted) {
                        emergency.editPlace(null)
                        screen = Screen.PLACE_EDIT
                    } else {
                        screen = Screen.CONSENT_PLACES
                    }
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
                onPrivacy = openPrivacy,
                onBack = back,
            )
        }
    }

    private fun requestLocation(from: Screen) {
        locationFor = from
        if (locationBlocked) {
            openOrIgnore(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, "package:$packageName".toUri()))
        } else {
            askLocation.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
        }
    }

    /** Before Android 13 the notification needs no permission. */
    private fun requestNotifications() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return
        askNotifications.launch(Manifest.permission.POST_NOTIFICATIONS)
    }

    /** Null until the build knows the address of the web page. */
    private val openPrivacy: (() -> Unit)? = BuildConfig.PRIVACY_URL.takeIf { it.isNotBlank() }?.let { url ->
        { openOrIgnore(Intent(Intent.ACTION_VIEW, url.toUri())) }
    }

    private fun openOrIgnore(intent: Intent) {
        try {
            startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            // No app for it on this phone: nothing to open.
        }
    }

    /** Opens the dialer with the number typed: the person presses call. No CALL_PHONE permission. */
    private fun dialEmergency() {
        openOrIgnore(Intent(Intent.ACTION_DIAL, "tel:$EMERGENCY_NUMBER".toUri()))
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
