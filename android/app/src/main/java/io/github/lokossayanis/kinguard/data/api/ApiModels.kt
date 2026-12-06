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
