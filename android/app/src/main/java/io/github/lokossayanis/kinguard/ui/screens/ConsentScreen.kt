package io.github.lokossayanis.kinguard.ui.screens

import androidx.annotation.StringRes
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
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R

/**
 * What the person agrees to, before Android asks (#73). Same wording as the web page
 * /privacy and docs/privacy.md: change the three together.
 */
enum class Consent(
    @param:StringRes val title: Int,
    @param:StringRes val lead: Int,
    val points: List<Int>,
    @param:StringRes val accept: Int,
) {
    LOCATION(
        R.string.consent_location_title,
        R.string.consent_location_lead,
        listOf(
            R.string.consent_location_when,
            R.string.consent_location_sos,
            R.string.consent_location_who,
            R.string.consent_location_kept,
            R.string.consent_location_change,
        ),
        R.string.consent_location_accept,
    ),
    PLACES(
        R.string.places_title,
        R.string.consent_places_lead,
        listOf(
            R.string.consent_places_stay,
            R.string.consent_places_sent,
            R.string.consent_places_others,
            R.string.consent_places_delete,
        ),
        R.string.consent_places_accept,
    ),
}

/** Refusing is one tap, as easy as accepting, and closes nothing else in the app. */
@Composable
fun ConsentScreen(consent: Consent, onAccept: () -> Unit, onReadMore: (() -> Unit)?, onBack: () -> Unit) {
    Scaffold(topBar = { KinGuardTopBar(title = stringResource(consent.title), onBack = onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Text(stringResource(consent.lead), style = MaterialTheme.typography.titleMedium)
                consent.points.forEach { point ->
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Icon(
                            painterResource(R.drawable.ic_shield_check),
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.padding(top = 2.dp).size(20.dp),
                        )
                        Text(stringResource(point), style = MaterialTheme.typography.bodyLarge)
                    }
                }
                Button(onClick = onAccept, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Text(stringResource(consent.accept))
                }
                OutlinedButton(onClick = onBack, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Text(stringResource(R.string.consent_later))
                }
                onReadMore?.let {
                    TextButton(onClick = it, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                        Text(stringResource(R.string.consent_more))
                    }
                }
            }
        }
    }
}
