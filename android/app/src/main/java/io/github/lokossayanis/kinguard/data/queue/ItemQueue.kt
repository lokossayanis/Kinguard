package io.github.lokossayanis.kinguard.data.queue

import android.content.Context
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import kotlinx.coroutines.flow.Flow

object ItemStatus {
    const val PENDING = "pending"
    const val SENT = "sent"
    /** The backend refused it for good (4xx). Kept only as a line in the activity list. */
    const val REJECTED = "rejected"
}

/**
 * One captured message. The text and sender stay on the phone only until the backend has
 * them: [ItemDao.markSent] and [ItemDao.markRejected] wipe them (data minimization).
 */
@Entity(tableName = "items", indices = [Index(value = ["fingerprint"], unique = true), Index(value = ["status", "capturedAt"])])
data class ItemEntity(
    @PrimaryKey val clientItemId: String,
    val fingerprint: String,
    val channel: String,
    val sourceApp: String,
    val conversationKey: String,
    val groupTitle: String?,
    val isGroup: Boolean,
    val senderName: String?,
    val senderNumber: String?,
    val text: String?,
    val occurredAt: Long,
    val capturedAt: Long,
    val status: String = ItemStatus.PENDING,
    val attempts: Int = 0,
    val lastError: String? = null,
    val sentAt: Long? = null,
)

/** What the activity list shows: never the content. */
data class ActivityRow(
    val clientItemId: String,
    val channel: String,
    val status: String,
    val capturedAt: Long,
    val sentAt: Long?,
)

@Dao
interface ItemDao {
    /** Returns -1 when the same message (same fingerprint) is already queued or sent. */
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insert(item: ItemEntity): Long

    @Query("SELECT * FROM items WHERE status = 'pending' ORDER BY capturedAt ASC LIMIT :limit")
    suspend fun pending(limit: Int): List<ItemEntity>

    @Query(
        "UPDATE items SET status = 'sent', sentAt = :at, text = NULL, senderName = NULL, senderNumber = NULL, " +
            "groupTitle = NULL, lastError = NULL WHERE clientItemId = :id",
    )
    suspend fun markSent(id: String, at: Long)

    @Query(
        "UPDATE items SET status = 'rejected', text = NULL, senderName = NULL, senderNumber = NULL, groupTitle = NULL, " +
            "lastError = :error WHERE clientItemId = :id",
    )
    suspend fun markRejected(id: String, error: String)

    @Query("UPDATE items SET attempts = attempts + 1, lastError = :error WHERE clientItemId = :id")
    suspend fun markAttemptFailed(id: String, error: String)

    @Query("SELECT COUNT(*) FROM items WHERE status = 'pending'")
    fun pendingCount(): Flow<Int>

    @Query("SELECT clientItemId, channel, status, capturedAt, sentAt FROM items ORDER BY capturedAt DESC LIMIT :limit")
    fun recent(limit: Int): Flow<List<ActivityRow>>

    /** Old history and messages that could not be sent for days are dropped, content included. */
    @Query("DELETE FROM items WHERE capturedAt < :before")
    suspend fun deleteOlderThan(before: Long): Int

    @Query("DELETE FROM items")
    suspend fun deleteAll()
}

@Database(entities = [ItemEntity::class], version = 1, exportSchema = false)
abstract class KinGuardDatabase : RoomDatabase() {
    abstract fun items(): ItemDao

    companion object {
        fun create(context: Context): KinGuardDatabase =
            Room.databaseBuilder(context, KinGuardDatabase::class.java, "kinguard.db")
                .fallbackToDestructiveMigration(dropAllTables = true)
                .build()
    }
}
