package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ReportPayload
import io.github.lokossayanis.kinguard.data.db.ActiveIncidentDao
import io.github.lokossayanis.kinguard.data.db.ActiveIncidentRow
import io.github.lokossayanis.kinguard.data.db.QueuedReportDao
import io.github.lokossayanis.kinguard.data.db.QueuedReportRow

private val json = ApiClient.DefaultJson

class RoomReportQueue(private val dao: QueuedReportDao) : ReportQueue {
    override suspend fun put(report: QueuedReport) =
        dao.put(QueuedReportRow(report.id, json.encodeToString(ReportPayload.serializer(), report.payload), report.queuedAtMs))

    override suspend fun all(): List<QueuedReport> = dao.all().mapNotNull { row ->
        val payload = storage { json.decodeFromString(ReportPayload.serializer(), row.payload) }
        if (payload == null) dao.remove(row.id) // unreadable: it would come back for ever
        payload?.let { QueuedReport(it, row.queuedAtMs) }
    }

    override suspend fun remove(id: String) = dao.remove(id)

    override suspend fun clear() = dao.clear()
}

class RoomIncidentMemory(private val dao: ActiveIncidentDao) : IncidentMemory {
    override suspend fun load(): ActiveIncident? =
        dao.load()?.let { json.decodeFromString(ActiveIncident.serializer(), it) }

    override suspend fun save(incident: ActiveIncident?) =
        if (incident == null) dao.clear() else dao.save(ActiveIncidentRow(json.encodeToString(ActiveIncident.serializer(), incident)))
}
