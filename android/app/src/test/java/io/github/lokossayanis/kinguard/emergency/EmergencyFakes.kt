package io.github.lokossayanis.kinguard.emergency

/** Disk that survives a "new process": pass the same instance to a second outbox or tracker. */
class FakeQueue(private val broken: Boolean = false) : ReportQueue {
    val reports = mutableListOf<QueuedReport>()

    override suspend fun put(report: QueuedReport) {
        check(!broken) { "disk full" }
        reports.add(report)
    }

    override suspend fun all() = reports.sortedByDescending { it.queuedAtMs }

    override suspend fun remove(id: String) {
        reports.removeAll { it.id == id }
    }

    override suspend fun clear() = reports.clear()
}

class FakeMemory(var saved: ActiveIncident? = null) : IncidentMemory {
    override suspend fun load() = saved

    override suspend fun save(incident: ActiveIncident?) {
        saved = incident
    }
}

/** Answers the given positions one after the other, then repeats the last. */
class FakeLocator(private vararg val fixes: Fix?) : Locator {
    var asked = 0

    override fun hasPermission() = true

    override suspend fun currentFix(timeoutMs: Long): Fix? = fixes[minOf(asked++, fixes.lastIndex)]
}
