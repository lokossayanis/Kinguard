package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.db.SavedPlaceDao
import io.github.lokossayanis.kinguard.data.db.SavedPlaceRow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PlacesStoreTest {
    private val home = SavedPlace("p1", "Maison", 6.40, 2.35, 8f, "Portail bleu derrière l'église")

    private class FakeDao : SavedPlaceDao {
        val rows = MutableStateFlow(emptyList<SavedPlaceRow>())
        override fun all() = rows
        override suspend fun save(places: List<SavedPlaceRow>) {
            rows.value = rows.value.filterNot { old -> places.any { it.id == old.id } } + places
        }
        override suspend fun delete(id: String) {
            rows.value = rows.value.filterNot { it.id == id }
        }
    }

    private class FakeOlder(var raw: String?) : OlderPlaces {
        override suspend fun read() = decodePlaces(raw)
        override suspend fun clear() {
            raw = null
        }
    }

    /** Exactly what the first test builds (#69) wrote. */
    private val raw = """[{"id":"p1","label":"Maison","lat":6.4,"lon":2.35,"accuracyM":8.0,"note":"Portail bleu derrière l'église"},{"id":"p2","label":"Travail","lat":6.37,"lon":2.42,"accuracyM":20.0}]"""

    @Test fun `places of the first test builds are taken over once`() = runTest {
        val dao = FakeDao()
        val older = FakeOlder(raw)
        val store = RoomPlacesStore(dao, older)
        assertEquals(listOf(home, SavedPlace("p2", "Travail", 6.37, 2.42, 20f)), store.places.first())
        assertEquals(null, older.raw)
        store.delete("p1")
        assertEquals(listOf("p2"), RoomPlacesStore(dao, older).places.first().map { it.id })
    }

    @Test fun `editing a place before the list was ever shown keeps the older ones`() = runTest {
        val store = RoomPlacesStore(FakeDao(), FakeOlder(raw))
        store.save(home.copy(label = "Chez moi"))
        assertEquals(setOf("Chez moi", "Travail"), store.places.first().map { it.label }.toSet())
    }

    @Test fun `unreadable older data reads as no places`() = runTest {
        for (bad in listOf(null, "", "{not json", "[{\"id\":1}]")) {
            assertTrue(RoomPlacesStore(FakeDao(), FakeOlder(bad)).places.first().isEmpty())
        }
    }
}
