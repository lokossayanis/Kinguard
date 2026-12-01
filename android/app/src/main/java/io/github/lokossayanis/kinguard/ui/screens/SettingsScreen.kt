package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.capture.MonitoredApp
import io.github.lokossayanis.kinguard.data.settings.Country
import io.github.lokossayanis.kinguard.data.settings.PhoneNumbers
import io.github.lokossayanis.kinguard.data.settings.TrustedPerson
import io.github.lokossayanis.kinguard.ui.UiState

data class PickedContact(val name: String, val phone: String)

@Composable
fun SettingsScreen(
    state: UiState,
    french: Boolean,
    versionName: String,
    serverUrl: String,
    installedApps: Set<MonitoredApp>,
    pickedContact: PickedContact?,
    onPickContact: () -> Unit,
    onPickedContactConsumed: () -> Unit,
    onCountry: (String) -> Unit,
    onLanguage: (String) -> Unit,
    onTrustedPerson: (TrustedPerson?) -> Unit,
    onPaused: (Boolean) -> Unit,
    onAppEnabled: (MonitoredApp, Boolean) -> Unit,
    onOpenAccess: () -> Unit,
    onUnpair: () -> Unit,
    onBack: () -> Unit,
) {
    val settings = state.settings
    var countryDialog by rememberSaveable { mutableStateOf(false) }
    var languageDialog by rememberSaveable { mutableStateOf(false) }
    var unpairDialog by rememberSaveable { mutableStateOf(false) }

    Scaffold(topBar = { KinGuardTopBar(title = stringResource(R.string.settings_title), onBack = onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                SectionHeader(stringResource(R.string.settings_section_you))
                ValueRow(
                    label = stringResource(R.string.settings_country),
                    value = settings.country.let { "${it.flag} ${it.displayName(french)}" },
                    onClick = { countryDialog = true },
                )
                ValueRow(
                    label = stringResource(R.string.settings_language),
                    value = languageLabel(settings.language),
                    onClick = { languageDialog = true },
                )

                HorizontalDivider(Modifier.padding(vertical = 8.dp))
                SectionHeader(stringResource(R.string.settings_section_trusted))
                TrustedPersonForm(
                    current = settings.trustedPerson,
                    country = settings.country,
                    pickedContact = pickedContact,
                    onPickContact = onPickContact,
                    onPickedContactConsumed = onPickedContactConsumed,
                    onSave = onTrustedPerson,
                )

                HorizontalDivider(Modifier.padding(vertical = 8.dp))
                SectionHeader(stringResource(R.string.settings_section_protection))
                SwitchRow(
                    label = stringResource(R.string.settings_pause),
                    description = stringResource(R.string.settings_pause_desc),
                    checked = settings.paused,
                    onChange = onPaused,
                )
                ValueRow(
                    label = stringResource(R.string.settings_notification_access),
                    value = stringResource(if (state.notificationAccess) R.string.settings_access_on else R.string.settings_access_off),
                    onClick = onOpenAccess,
                )
                Text(stringResource(R.string.settings_apps), style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 8.dp))
                MonitoredApp.entries.forEach { app ->
                    SwitchRow(
                        label = app.displayName,
                        description = if (app != MonitoredApp.SMS && app !in installedApps) stringResource(R.string.settings_app_not_installed) else null,
                        checked = settings.isEnabled(app),
                        onChange = { onAppEnabled(app, it) },
                    )
                }

                HorizontalDivider(Modifier.padding(vertical = 8.dp))
                SectionHeader(stringResource(R.string.settings_section_device))
                OutlinedButton(onClick = { unpairDialog = true }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                    Text(stringResource(R.string.settings_unpair), color = MaterialTheme.colorScheme.error)
                }
                Text(
                    stringResource(R.string.settings_version, versionName) + "\n" + stringResource(R.string.settings_server, serverUrl),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
        }
    }

    if (countryDialog) {
        ChoiceDialog(
            title = stringResource(R.string.settings_country),
            options = Country.entries.map { it.code to "${it.flag} ${it.displayName(french)}" },
            selected = settings.countryCode,
            onSelect = {
                onCountry(it)
                countryDialog = false
            },
            onDismiss = { countryDialog = false },
        )
    }
    if (languageDialog) {
        ChoiceDialog(
            title = stringResource(R.string.settings_language),
            options = listOf("" to stringResource(R.string.settings_language_system), "en" to "English", "fr" to "Français"),
            selected = settings.language,
            onSelect = {
                languageDialog = false
                onLanguage(it)
            },
            onDismiss = { languageDialog = false },
        )
    }
    if (unpairDialog) {
        AlertDialog(
            onDismissRequest = { unpairDialog = false },
            title = { Text(stringResource(R.string.settings_unpair_confirm_title)) },
            text = { Text(stringResource(R.string.settings_unpair_confirm_body)) },
            confirmButton = {
                TextButton(onClick = {
                    unpairDialog = false
                    onUnpair()
                }) { Text(stringResource(R.string.action_confirm), color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { unpairDialog = false }) { Text(stringResource(R.string.action_cancel)) } },
        )
    }
}

@Composable
private fun languageLabel(tag: String): String = when (tag) {
    "en" -> "English"
    "fr" -> "Français"
    else -> stringResource(R.string.settings_language_system)
}

@Composable
private fun TrustedPersonForm(
    current: TrustedPerson?,
    country: Country,
    pickedContact: PickedContact?,
    onPickContact: () -> Unit,
    onPickedContactConsumed: () -> Unit,
    onSave: (TrustedPerson?) -> Unit,
) {
    var name by rememberSaveable(current) { mutableStateOf(current?.name.orEmpty()) }
    var phone by rememberSaveable(current) { mutableStateOf(current?.phone.orEmpty()) }
    var error by rememberSaveable { mutableStateOf(false) }
    var saved by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(pickedContact) {
        pickedContact?.let {
            name = it.name
            phone = it.phone
            error = false
            saved = false
            onPickedContactConsumed()
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(stringResource(R.string.settings_trusted_explain), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        OutlinedButton(onClick = onPickContact, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(stringResource(R.string.settings_trusted_pick))
        }
        OutlinedTextField(
            value = name,
            onValueChange = {
                name = it
                saved = false
            },
            label = { Text(stringResource(R.string.settings_trusted_name)) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = phone,
            onValueChange = {
                phone = it
                saved = false
            },
            label = { Text(stringResource(R.string.settings_trusted_phone)) },
            placeholder = { Text("${country.dialCode} …") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
            isError = error,
            modifier = Modifier.fillMaxWidth(),
        )
        if (error) Text(stringResource(R.string.settings_trusted_invalid), color = MaterialTheme.colorScheme.error)
        if (saved) Text(stringResource(R.string.settings_trusted_saved), color = MaterialTheme.colorScheme.primary)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(
                onClick = {
                    val normalized = PhoneNumbers.normalize(phone, country)
                    if (name.isBlank() || normalized == null) {
                        error = true
                    } else {
                        error = false
                        phone = normalized
                        onSave(TrustedPerson(name.trim(), normalized))
                        saved = true
                    }
                },
                modifier = Modifier.weight(1f).heightIn(min = 48.dp),
            ) { Text(stringResource(R.string.settings_trusted_save)) }
            if (current != null) {
                TextButton(onClick = { onSave(null) }, modifier = Modifier.heightIn(min = 48.dp)) {
                    Text(stringResource(R.string.settings_trusted_remove))
                }
            }
        }
    }
}

@Composable
private fun ValueRow(label: String, value: String, onClick: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().heightIn(min = 56.dp).clickable(role = Role.Button, onClick = onClick).padding(vertical = 8.dp),
        verticalArrangement = Arrangement.Center,
    ) {
        Text(label, style = MaterialTheme.typography.bodyLarge)
        Text(value, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.primary)
    }
}

@Composable
private fun SwitchRow(label: String, description: String?, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = 56.dp)
            .toggleable(value = checked, role = Role.Switch, onValueChange = onChange)
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(label, style = MaterialTheme.typography.bodyLarge)
            description?.let { Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
        Switch(checked = checked, onCheckedChange = null)
    }
}

@Composable
private fun ChoiceDialog(
    title: String,
    options: List<Pair<String, String>>,
    selected: String,
    onSelect: (String) -> Unit,
    onDismiss: () -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                options.forEach { (value, label) ->
                    Row(
                        Modifier.fillMaxWidth().heightIn(min = 48.dp)
                            .selectable(selected = value == selected, role = Role.RadioButton, onClick = { onSelect(value) }),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = value == selected, onClick = null)
                        Text(label, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(start = 12.dp))
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.action_cancel)) } },
    )
}
