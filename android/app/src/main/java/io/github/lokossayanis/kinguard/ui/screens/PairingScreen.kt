package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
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
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.ui.PairState

private const val CODE_LENGTH = 6

@Composable
fun PairingScreen(
    pairState: PairState,
    revoked: Boolean,
    showServerField: Boolean,
    defaultServerUrl: String,
    currentServerUrl: String?,
    onPair: (code: String, serverUrl: String?) -> Unit,
) {
    var code by rememberSaveable { mutableStateOf("") }
    var server by rememberSaveable { mutableStateOf(currentServerUrl ?: defaultServerUrl) }
    val working = pairState is PairState.Working
    val canSubmit = code.length == CODE_LENGTH && !working
    val submit = { if (canSubmit) onPair(code, server.takeIf { showServerField }) }

    Scaffold { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Icon(
                    painterResource(R.drawable.ic_shield_check),
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.padding(top = 32.dp).size(72.dp),
                )
                Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineMedium)
                Text(
                    stringResource(R.string.tagline),
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center,
                )
                Text(
                    stringResource(R.string.pair_title),
                    style = MaterialTheme.typography.titleLarge,
                    modifier = Modifier.fillMaxWidth().padding(top = 16.dp),
                )
                if (revoked) {
                    Text(stringResource(R.string.pair_revoked), color = MaterialTheme.colorScheme.error, modifier = Modifier.fillMaxWidth())
                }
                Text(stringResource(R.string.pair_body), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.fillMaxWidth())
                OutlinedTextField(
                    value = code,
                    onValueChange = { v -> code = v.filter { it.isDigit() }.take(CODE_LENGTH) },
                    label = { Text(stringResource(R.string.pair_code_label)) },
                    singleLine = true,
                    textStyle = MaterialTheme.typography.headlineSmall,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword, imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { submit() }),
                    modifier = Modifier.fillMaxWidth(),
                )
                if (showServerField) {
                    OutlinedTextField(
                        value = server,
                        onValueChange = { server = it.trim() },
                        label = { Text(stringResource(R.string.pair_server_label)) },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
                (pairState as? PairState.Failed)?.let { failure ->
                    Text(
                        stringResource(failure.messageRes()),
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodyLarge,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
                Button(onClick = submit, enabled = canSubmit, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    if (working) {
                        CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                    } else {
                        Text(stringResource(R.string.pair_button))
                    }
                }
            }
        }
    }
}

private fun PairState.Failed.messageRes(): Int = when (kind) {
    ApiResult.Kind.REJECTED, ApiResult.Kind.AUTH -> R.string.pair_error_code
    ApiResult.Kind.NETWORK -> R.string.pair_error_network
    ApiResult.Kind.CONFIG -> R.string.pair_error_config
    ApiResult.Kind.RATE_LIMITED, ApiResult.Kind.SERVER -> R.string.pair_error_server
}
