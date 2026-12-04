package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.capture.MonitoredApp
import io.github.lokossayanis.kinguard.ui.ManualResult

/** Manual check: works without notification access (paste or share from another app). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun CheckScreen(
    initialText: String,
    onSend: (text: String, fromApp: String, onResult: (ManualResult) -> Unit) -> Unit,
    onBack: () -> Unit,
) {
    var text by rememberSaveable(initialText) { mutableStateOf(initialText) }
    var fromApp by rememberSaveable { mutableStateOf(MonitoredApp.WHATSAPP.id) }
    var result by rememberSaveable { mutableStateOf<ManualResult?>(null) }
    var sending by rememberSaveable { mutableStateOf(false) }

    Scaffold(topBar = { KinGuardTopBar(title = stringResource(R.string.check_title), onBack = onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Text(stringResource(R.string.check_body), style = MaterialTheme.typography.bodyLarge)
                OutlinedTextField(
                    value = text,
                    onValueChange = {
                        text = it
                        result = null
                    },
                    label = { Text(stringResource(R.string.check_text_label)) },
                    minLines = 5,
                    modifier = Modifier.fillMaxWidth(),
                )
                Text(stringResource(R.string.check_from), style = MaterialTheme.typography.titleMedium)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    MonitoredApp.entries.forEach { app ->
                        FilterChip(selected = fromApp == app.id, onClick = { fromApp = app.id }, label = { Text(app.displayName) })
                    }
                    FilterChip(selected = fromApp == "other", onClick = { fromApp = "other" }, label = { Text(stringResource(R.string.check_from_other)) })
                }
                Button(
                    onClick = {
                        sending = true
                        onSend(text, fromApp) {
                            sending = false
                            result = it
                            if (it != ManualResult.DUPLICATE) text = ""
                        }
                    },
                    enabled = text.isNotBlank() && !sending,
                    modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                ) { Text(stringResource(R.string.check_send)) }
                result?.let {
                    val message = when (it) {
                        ManualResult.SENT -> R.string.check_queued
                        ManualResult.QUEUED_OFFLINE -> R.string.check_queued_offline
                        ManualResult.DUPLICATE -> R.string.check_duplicate
                    }
                    Text(
                        stringResource(message),
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
            }
        }
    }
}
