package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R

/** Shown before sending the user to the system's notification access screen (#35). */
@Composable
fun AccessScreen(onOpenSettings: () -> Unit, onNotNow: () -> Unit, onBack: () -> Unit) {
    Scaffold(topBar = { KinGuardTopBar(title = "", onBack = onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                Text(stringResource(R.string.access_title), style = MaterialTheme.typography.headlineSmall)
                Text(stringResource(R.string.access_intro), style = MaterialTheme.typography.bodyLarge)
                InfoBlock(stringResource(R.string.access_reads_title), stringResource(R.string.access_reads_body))
                InfoBlock(stringResource(R.string.access_never_title), stringResource(R.string.access_never_body))
                InfoBlock(stringResource(R.string.access_keeps_title), stringResource(R.string.access_keeps_body))
                Button(onClick = onOpenSettings, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Text(stringResource(R.string.access_open_settings))
                }
                TextButton(onClick = onNotNow, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                    Text(stringResource(R.string.access_not_now))
                }
                Text(
                    stringResource(R.string.access_restricted_hint),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}
