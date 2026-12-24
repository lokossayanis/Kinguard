package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.emergency.ActiveIncident
import io.github.lokossayanis.kinguard.ui.UiState

/**
 * Home (#69): two big buttons, SOS for oneself and "I'm a witness" for someone else; the
 * incident in progress on top when there is one; saved places and the relative below.
 */
@Composable
fun HomeScreen(
    state: UiState,
    active: ActiveIncident?,
    locationAllowed: Boolean,
    onSos: () -> Unit,
    onWitness: () -> Unit,
    onOpenActive: () -> Unit,
    onOpenPlaces: () -> Unit,
    onOpenSettings: () -> Unit,
    onOpenLocation: () -> Unit,
) {
    Scaffold(
        topBar = {
            KinGuardTopBar(title = stringResource(R.string.app_name)) {
                IconButton(onClick = onOpenSettings) {
                    Icon(painterResource(R.drawable.ic_settings), contentDescription = stringResource(R.string.home_settings))
                }
            }
        },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                active?.let { ActiveBanner(it, onOpenActive) }
                BigButton(
                    title = stringResource(R.string.home_sos),
                    hint = stringResource(R.string.home_sos_hint),
                    container = MaterialTheme.colorScheme.error,
                    content = MaterialTheme.colorScheme.onError,
                    minHeight = 140,
                    onClick = onSos,
                )
                BigButton(
                    title = stringResource(R.string.home_witness),
                    hint = stringResource(R.string.home_witness_hint),
                    container = MaterialTheme.colorScheme.primary,
                    content = MaterialTheme.colorScheme.onPrimary,
                    minHeight = 96,
                    onClick = onWitness,
                )
                OutlinedButton(onClick = onOpenPlaces, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Icon(painterResource(R.drawable.ic_place), contentDescription = null, modifier = Modifier.size(20.dp))
                    Text(stringResource(R.string.home_places), modifier = Modifier.padding(start = 8.dp))
                }
                if (!locationAllowed) LocationCard(onOpenLocation)
                RelativeRow(state, onOpenSettings)
                state.pairing?.accountName?.let {
                    Text(
                        stringResource(R.string.home_account, it),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun BigButton(title: String, hint: String, container: androidx.compose.ui.graphics.Color, content: androidx.compose.ui.graphics.Color, minHeight: Int, onClick: () -> Unit) {
    Button(
        onClick = onClick,
        shape = RoundedCornerShape(20.dp),
        colors = ButtonDefaults.buttonColors(containerColor = container, contentColor = content),
        // One label for screen readers: "SOS, I need help".
        modifier = Modifier.fillMaxWidth().heightIn(min = minHeight.dp).semantics { contentDescription = "$title, $hint" },
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(title, fontSize = if (minHeight > 120) 44.sp else 26.sp, fontWeight = FontWeight.Bold)
            Text(hint, style = MaterialTheme.typography.bodyLarge)
        }
    }
}

@Composable
private fun ActiveBanner(active: ActiveIncident, onOpen: () -> Unit) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.errorContainer,
            contentColor = MaterialTheme.colorScheme.onErrorContainer,
        ),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(
                stringResource(R.string.home_active, stringResource(active.type.labelRes())),
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.weight(1f),
            )
            Button(onClick = onOpen, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.home_active_open)) }
        }
    }
}

/** Asked while things are calm, so that the first SOS does not start with a system dialog. */
@Composable
private fun LocationCard(onOpen: () -> Unit) {
    StatusCard(
        icon = R.drawable.ic_place,
        title = stringResource(R.string.home_location_title),
        body = stringResource(R.string.home_location_body),
        container = MaterialTheme.colorScheme.secondaryContainer,
        onContainer = MaterialTheme.colorScheme.onSecondaryContainer,
    ) {
        Button(onClick = onOpen, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.home_location_button)) }
    }
}

@Composable
private fun RelativeRow(state: UiState, onOpenSettings: () -> Unit) {
    val person = state.settings.trustedPerson
    if (person != null) {
        Text(stringResource(R.string.home_relative, person.name), style = MaterialTheme.typography.bodyLarge)
        return
    }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(stringResource(R.string.home_relative_missing), style = MaterialTheme.typography.bodyLarge)
        OutlinedButton(onClick = onOpenSettings, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(stringResource(R.string.home_relative_add))
        }
    }
}
