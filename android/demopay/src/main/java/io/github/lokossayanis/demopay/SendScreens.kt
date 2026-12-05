package io.github.lokossayanis.demopay

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp

@Composable
private fun Page(title: String, content: @Composable () -> Unit) {
    Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text(title, style = MaterialTheme.typography.headlineSmall, modifier = Modifier.semantics { heading() })
        content()
    }
}

@Composable
private fun BigButton(text: String, onClick: () -> Unit) {
    Button(onClick = onClick, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
        Text(text, style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
private fun SecondaryButton(text: String, onClick: () -> Unit) {
    OutlinedButton(onClick = onClick, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text(text) }
}

@Composable
fun SendScreen(
    form: Screen.Send,
    onEdit: (String, String) -> Unit,
    onContinue: () -> Unit,
    onCancel: () -> Unit,
) = Page(stringResource(R.string.send_money)) {
    OutlinedTextField(
        value = form.number,
        onValueChange = { onEdit(it.take(20), form.amount) },
        label = { Text(stringResource(R.string.recipient)) },
        placeholder = { Text(stringResource(R.string.recipient_hint)) },
        isError = form.error == SendError.NUMBER,
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone, imeAction = ImeAction.Next),
        modifier = Modifier.fillMaxWidth(),
    )
    OutlinedTextField(
        value = form.amount,
        onValueChange = { onEdit(form.number, it.take(9)) },
        label = { Text(stringResource(R.string.amount)) },
        isError = form.error == SendError.AMOUNT || form.error == SendError.FUNDS,
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
        modifier = Modifier.fillMaxWidth(),
    )
    form.error?.let { ErrorText(it) }
    BigButton(stringResource(R.string.continue_), onContinue)
    SecondaryButton(stringResource(R.string.cancel), onCancel)
}

@Composable
private fun ErrorText(error: SendError) {
    val text = when (error) {
        SendError.NUMBER -> R.string.error_number
        SendError.AMOUNT -> R.string.error_amount
        SendError.FUNDS -> R.string.error_funds
    }
    Text(
        stringResource(text),
        color = MaterialTheme.colorScheme.error,
        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
    )
}

@Composable
fun ConfirmScreen(c: Screen.Confirm, onConfirm: () -> Unit, onBack: () -> Unit) =
    Page(stringResource(R.string.confirm_title)) {
        Text(
            stringResource(R.string.confirm_body, formatFcfa(c.amount), c.number),
            style = MaterialTheme.typography.titleLarge,
        )
        BigButton(stringResource(R.string.confirm), onConfirm)
        SecondaryButton(stringResource(R.string.back), onBack)
    }

@Composable
fun DoneScreen(t: Transfer, balance: Long, onHome: () -> Unit) = Page(stringResource(R.string.done_title)) {
    Text(
        stringResource(R.string.done_body, formatFcfa(t.amount), t.counterpart, formatFcfa(balance)),
        style = MaterialTheme.typography.titleLarge,
    )
    BigButton(stringResource(R.string.home), onHome)
}
