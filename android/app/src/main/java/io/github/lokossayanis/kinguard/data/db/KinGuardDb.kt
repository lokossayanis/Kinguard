package io.github.lokossayanis.kinguard.data.db

import android.content.Context
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

/**
 * What the phone keeps on disk for emergencies (#71): the saved places, the reports waiting
 * for the network and the incident in progress. In the app's private storage, excluded from
 * backups and device transfer (data_extraction_rules.xml): it never leaves the phone as is.
 */
@Database(
    entities = [SavedPlaceRow::class, QueuedReportRow::class, ActiveIncidentRow::class],
    version = 1,
)
abstract class KinGuardDb : RoomDatabase() {
    abstract fun places(): SavedPlaceDao
    abstract fun reports(): QueuedReportDao
    abstract fun incident(): ActiveIncidentDao

    companion object {
        fun open(context: Context): KinGuardDb =
            Room.databaseBuilder(context.applicationContext, KinGuardDb::class.java, "kinguard.db").build()
    }
}

@Entity(tableName = "saved_places")
data class SavedPlaceRow(
    @PrimaryKey val id: String,
    val label: String,
    val lat: Double,
    val lon: Double,
    val accuracyM: Float,
    val note: String,
)

@Dao
interface SavedPlaceDao {
    @Query("SELECT * FROM saved_places ORDER BY label COLLATE NOCASE, id")
    fun all(): Flow<List<SavedPlaceRow>>

    @Upsert
    suspend fun save(places: List<SavedPlaceRow>)

    @Query("DELETE FROM saved_places WHERE id = :id")
    suspend fun delete(id: String)
}

/** [payload] is the exact JSON body of `POST /reports`, sent again unchanged. */
@Entity(tableName = "queued_reports")
data class QueuedReportRow(
    @PrimaryKey val id: String,
    val payload: String,
    val queuedAtMs: Long,
)

@Dao
interface QueuedReportDao {
    @Upsert
    suspend fun put(report: QueuedReportRow)

    @Query("SELECT * FROM queued_reports ORDER BY queuedAtMs DESC")
    suspend fun all(): List<QueuedReportRow>

    @Query("DELETE FROM queued_reports WHERE id = :id")
    suspend fun remove(id: String)

    @Query("DELETE FROM queued_reports")
    suspend fun clear()
}

/** At most one row: a phone follows one incident at a time. */
@Entity(tableName = "active_incident")
data class ActiveIncidentRow(
    val incident: String,
    @PrimaryKey val slot: Int = 0,
)

@Dao
interface ActiveIncidentDao {
    @Query("SELECT incident FROM active_incident WHERE slot = 0")
    suspend fun load(): String?

    @Upsert
    suspend fun save(row: ActiveIncidentRow)

    @Query("DELETE FROM active_incident")
    suspend fun clear()
}
