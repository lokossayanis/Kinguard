package io.github.lokossayanis.demopay

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// A fictional brand, deliberately unlike any real mobile money app, and unlike KinGuard's
// green so the two apps never blur on screen. Text on its container is at least 4.5:1.
private val Colors = lightColorScheme(
    primary = Color(0xFF3E2F9B),            // white on it: 10.1:1
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFE4DFFF),
    onPrimaryContainer = Color(0xFF14005E),
    tertiaryContainer = Color(0xFFFFDDB0),  // the DEMO banner
    onTertiaryContainer = Color(0xFF281800),
    background = Color(0xFFF6F5FB),
    onBackground = Color(0xFF1B1B21),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF1B1B21),
    onSurfaceVariant = Color(0xFF47464F),
    error = Color(0xFFB3261E),
)

@Composable
fun DemoPayTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = Colors, content = content)
}
