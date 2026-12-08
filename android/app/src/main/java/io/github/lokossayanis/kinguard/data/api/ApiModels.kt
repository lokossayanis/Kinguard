package io.github.lokossayanis.kinguard.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// Wire format of the Android <-> backend API. Reports come with #62/#71: docs/api/incidents-api.md.

@Serializable
data class PairRequest(
    val code: String,
    val device: DeviceInfo,
)

@Serializable
data class DeviceInfo(
    val model: String,
    @SerialName("os_version") val osVersion: Int,
    @SerialName("app_version") val appVersion: String,
    val locale: String,
)

@Serializable
data class PairResponse(
    @SerialName("device_id") val deviceId: String,
    @SerialName("device_token") val deviceToken: String,
    @SerialName("account_name") val accountName: String? = null,
)

@Serializable
data class DeviceSettingsPayload(
    val country: String,
    val language: String,
    /** The relative who receives the alert link when this person is the victim. */
    @SerialName("trusted_person") val trustedPerson: TrustedPersonPayload?,
)

@Serializable
data class TrustedPersonPayload(
    val name: String,
    val phone: String,
)

@Serializable
data class ErrorEnvelope(val error: ErrorBody)

@Serializable
data class ErrorBody(val code: String, val message: String? = null)

// Reports and the reporter's own incident (#69, #71): docs/api/incidents-api.md.

@Serializable
data class PositionPayload(
    val lat: Double,
    val lon: Double,
    @SerialName("accuracy_m") val accuracyM: Float,
    val source: String,
    /** ISO 8601 with a timezone: the server refuses a time without one. */
    @SerialName("fixed_at") val fixedAt: String,
)

@Serializable
data class ReportPayload(
    val type: String,
    val position: PositionPayload,
    val landmark: String?,
    /** Label only ("Home"), and only with source saved_place. */
    @SerialName("saved_place") val savedPlace: String?,
    val role: String,
    /** Drawn once per report: a retry with the same id is never counted twice. */
    @SerialName("client_report_id") val clientReportId: String,
)

@Serializable
data class ReportResponse(
    @SerialName("report_id") val reportId: String,
    @SerialName("incident_id") val incidentId: String,
    @SerialName("incident_state") val incidentState: String,
    val confirmations: Int,
)

/** `GET /devices/me/incidents/{id}`: what the reporter may see of its incident (proposal). */
@Serializable
data class MyIncidentResponse(
    val state: String,
    val confirmations: Int = 1,
    @SerialName("unit_name") val unitName: String? = null,
    @SerialName("eta_at") val etaAt: String? = null,
)
