package io.github.lokossayanis.kinguard.emergency.interim

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import io.github.lokossayanis.kinguard.emergency.SavedPlace
import io.github.lokossayanis.kinguard.emergency.SavedPlacesStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json

private val Context.placesStore: DataStore<Preferences> by preferencesDataStore(name = "saved_places")

/**
 * INTERIM until #71 (Raoul) moves saved places to Room. A JSON list in a DataStore file of
 * this app: on the phone only, excluded from backups (data_extraction_rules.xml).
 */
class DataStorePlacesStore(context: Context) : SavedPlacesStore {
    private val store = context.applicationContext.placesStore
    private val key = stringPreferencesKey("places_v1")

    override val places: Flow<List<SavedPlace>> = store.data.map { decodePlaces(it[key]) }

    override suspend fun save(place: SavedPlace) {
        store.edit { p ->
            val list = decodePlaces(p[key]).filterNot { it.id == place.id } + place
            p[key] = encodePlaces(list)
        }
    }

    override suspend fun delete(id: String) {
        store.edit { p -> p[key] = encodePlaces(decodePlaces(p[key]).filterNot { it.id == id }) }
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
private val serializer = ListSerializer(StoredPlace.serializer())

/** Unreadable data (an older format, a corrupt file) reads as "no places", never a crash. */
internal fun decodePlaces(raw: String?): List<SavedPlace> =
    raw?.let { runCatching { json.decodeFromString(serializer, it) }.getOrNull() }.orEmpty()
        .map { SavedPlace(it.id, it.label, it.lat, it.lon, it.accuracyM, it.note) }

internal fun encodePlaces(places: List<SavedPlace>): String =
    json.encodeToString(serializer, places.map { StoredPlace(it.id, it.label, it.lat, it.lon, it.accuracyM, it.note) })
