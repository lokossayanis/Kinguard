package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.emergency.location.fusedSource
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GeoTest {
    private val start = Fix(6.3703, 2.4186, 12f, FixSource.GPS, 1_000)

    /** 0.001 degree of latitude is about 111 m. */
    private fun at(metresNorth: Double, accuracyM: Float, ms: Long = 31_000) =
        start.copy(lat = start.lat + metresNorth / 111_195, accuracyM = accuracyM, fixedAtMs = ms)

    @Test fun `distances match the map`() {
        assertEquals(0.0, distanceM(start, start), 0.001)
        assertEquals(250.0, distanceM(start, at(250.0, 12f)), 0.5)
        // Cotonou (Etoile Rouge) to Porto-Novo: about 28 km as the crow flies.
        val portoNovo = start.copy(lat = 6.4969, lon = 2.6289)
        assertEquals(27_200.0, distanceM(start, portoNovo), 1_000.0)
    }

    @Test fun `a person being driven is followed`() {
        assertTrue(tellsMore(null, start))
        assertTrue(tellsMore(start, at(250.0, 12f)))
        assertTrue(tellsMore(start, at(900.0, 400f)))
    }

    @Test fun `a person lying still is not located worse with time`() {
        assertFalse(tellsMore(start, at(6.0, 12f)))
        assertFalse(tellsMore(start, at(40.0, 60f)))
        assertFalse(tellsMore(start, at(500.0, 2_000f)))
    }

    @Test fun `a clearly better position replaces a vague one`() {
        val vague = start.copy(accuracyM = 800f)
        assertTrue(tellsMore(vague, at(30.0, 15f)))
        assertFalse(tellsMore(vague, at(30.0, 700f)))
    }

    @Test fun `an older position never replaces a newer one`() {
        assertFalse(tellsMore(start, at(250.0, 12f, ms = 1_000)))
        assertFalse(tellsMore(start, at(250.0, 5f, ms = 500)))
    }

    @Test fun `a fused position counts as GPS only when it is precise`() {
        assertEquals(FixSource.GPS, fusedSource(12f))
        assertEquals(FixSource.GPS, fusedSource(50f))
        assertEquals(FixSource.NETWORK, fusedSource(51f))
    }
}
