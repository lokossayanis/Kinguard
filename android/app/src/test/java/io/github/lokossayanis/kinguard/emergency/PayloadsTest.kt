package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.emergency.interim.decodePlaces
import io.github.lokossayanis.kinguard.emergency.interim.encodePlaces
import io.github.lokossayanis.kinguard.ui.screens.formatDistance
import io.github.lokossayanis.kinguard.ui.screens.formatWait
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Locale

class PayloadsTest {
    private val gps = Fix(6.3703, 2.4186, 12f, FixSource.GPS, 1_796_000_000_000)
    private val home = SavedPlace("p1", "Maison", 6.40, 2.35, 25f, "Portail bleu derrière l'église")

    @Test fun `a witness report sends the live fix`() {
        val p = buildReportPayload(ReportDraft(IncidentType.ROAD_CRASH, ReporterRole.WITNESS, "  Carrefour Vèdoko ", null), gps, "c1")
        assertEquals("road_crash", p.type)
        assertEquals("witness", p.role)
        assertEquals("gps", p.position.source)
        assertEquals(6.3703, p.position.lat, 0.0)
        assertEquals("Carrefour Vèdoko", p.landmark)
        assertNull(p.savedPlace)
        assertEquals("c1", p.clientReportId)
        assertTrue("fixed_at carries a timezone", p.position.fixedAt.endsWith("Z"))
    }

    @Test fun `at a saved place its position and label replace the GPS`() {
        val p = buildReportPayload(ReportDraft(IncidentType.CHILDBIRTH, ReporterRole.VICTIM, "", home), gps, "c2")
        assertEquals("saved_place", p.position.source)
        assertEquals(6.40, p.position.lat, 0.0)
        assertEquals(25f, p.position.accuracyM)
        assertEquals("Maison", p.savedPlace)
        assertEquals("victim", p.role)
        // The place directions stand in for an empty landmark.
        assertEquals("Portail bleu derrière l'église", p.landmark)
    }

    @Test fun `a typed landmark wins over the place note`() {
        val p = buildReportPayload(ReportDraft(IncidentType.INJURY, ReporterRole.WITNESS, "Devant la pharmacie", home), gps, "c3")
        assertEquals("Devant la pharmacie", p.landmark)
    }

    @Test fun `texts are cut to the server limits and empty ones are null`() {
        val long = "x".repeat(500)
        val p = buildReportPayload(ReportDraft(IncidentType.OTHER, ReporterRole.WITNESS, long, home.copy(label = "L".repeat(90))), gps, "c4")
        assertEquals(LANDMARK_MAX, p.landmark!!.length)
        assertEquals(SAVED_PLACE_LABEL_MAX, p.savedPlace!!.length)
        val q = buildReportPayload(ReportDraft(IncidentType.OTHER, ReporterRole.WITNESS, "   ", null), gps, "c5")
        assertNull(q.landmark)
    }

    @Test fun `accuracy stays within what the server accepts`() {
        val p = buildReportPayload(ReportDraft(IncidentType.FIRE, ReporterRole.WITNESS, "", null), gps.copy(accuracyM = 0f), "c6")
        assertEquals(1f, p.position.accuracyM)
    }

    @Test fun `unknown states read as reported and closed ones are not open`() {
        assertEquals(IncidentState.REPORTED, IncidentState.fromWire("teleported"))
        assertEquals(IncidentState.EN_ROUTE, IncidentState.fromWire("en_route"))
        assertFalse(IncidentState.CLOSED.isOpen)
        assertFalse(IncidentState.DISMISSED.isOpen)
        assertTrue(IncidentState.ARRIVED.isOpen)
    }

    @Test fun `only well-formed incident ids go into a URL`() {
        assertTrue(isIncidentId("inc_23f7ced80000000c"))
        assertFalse(isIncidentId("inc_../../admin"))
        assertFalse(isIncidentId(null))
    }

    @Test fun `saved places survive a round trip and bad data reads as none`() {
        val list = listOf(home, home.copy(id = "p2", label = "Travail", note = ""))
        assertEquals(list, decodePlaces(encodePlaces(list)))
        assertEquals(emptyList<SavedPlace>(), decodePlaces("{not json"))
        assertEquals(emptyList<SavedPlace>(), decodePlaces(null))
    }

    @Test fun `distances and waits read like a person says them`() {
        assertEquals("10 m", formatDistance(12f, Locale.FRANCE))
        assertEquals("1,2 km", formatDistance(1234f, Locale.FRANCE))
        assertEquals("1.2 km", formatDistance(1234f, Locale.UK))
        assertEquals("1 min", formatWait(5))
        assertEquals("9 min", formatWait(540))
        assertEquals("1 h 05", formatWait(3900))
    }
}
