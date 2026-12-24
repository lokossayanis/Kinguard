package io.github.lokossayanis.kinguard.emergency

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import io.github.lokossayanis.kinguard.data.db.SavedPlaceDao
import io.github.lokossayanis.kinguard.data.db.SavedPlaceRow
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json

/** Saved places, in the app's own database: on the phone only. No code sends this list. */
class RoomPlacesStore(private val dao: SavedPlaceDao, private val older: OlderPlaces) : SavedPlacesStore {
    private val importing = Mutex()
    private var imported = false

    override val places: Flow<List<SavedPlace>> = flow {
        importOlder()
        emitAll(dao.all().map { rows -> rows.map { SavedPlace(it.id, it.label, it.lat, it.lon, it.accuracyM, it.note) } })
    }

    override suspend fun save(place: SavedPlace) {
        importOlder()
        dao.save(listOf(place.toRow()))
    }

    override suspend fun delete(id: String) {
        importOlder()
        dao.delete(id)
    }

    /** Cleared only once the rows are written: a crash in between imports them again. */
    private suspend fun importOlder() = importing.withLock {
        if (imported) return@withLock
        storage {
            val list = older.read()
            if (list.isNotEmpty()) {
                dao.save(list.map { it.toRow() })
                older.clear()
            }
        }
        imported = true
    }

    private fun SavedPlace.toRow() = SavedPlaceRow(id, label, lat, lon, accuracyM, note)
}

/** Places saved by the first test builds (#69), before the database. */
interface OlderPlaces {
    suspend fun read(): List<SavedPlace>

    suspend fun clear()
}

private val Context.placesStore: DataStore<Preferences> by preferencesDataStore(name = "saved_places")

class DataStorePlaces(context: Context) : OlderPlaces {
    private val store = context.applicationContext.placesStore
    private val key = stringPreferencesKey("places_v1")

    override suspend fun read(): List<SavedPlace> = decodePlaces(store.data.first()[key])

    override suspend fun clear() {
        store.edit { it.remove(key) }
    }
}

@Serializable
private data class StoredPlace(
    val id: String,
    val label: String,
    val lat: Double,
    val lon: Double,
    val accuracyM: Float,
    val note: String = "",
)

private val json = Json { ignoreUnknownKeys = true }

/** Unreadable data reads as "no places", never a crash. */
internal fun decodePlaces(raw: String?): List<SavedPlace> =
    raw?.let { runCatching { json.decodeFromString(ListSerializer(StoredPlace.serializer()), it) }.getOrNull() }.orEmpty()
        .map { SavedPlace(it.id, it.label, it.lat, it.lon, it.accuracyM, it.note) }
