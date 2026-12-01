package io.github.lokossayanis.kinguard.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// Wire format of the Android <-> backend API. Source of truth: docs/api/android-api.md (#36).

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
data class ItemPayload(
    @SerialName("client_item_id") val clientItemId: String,
    val channel: String,
    @SerialName("source_app") val sourceApp: String,
    val conversation: ConversationPayload,
    val sender: SenderPayload,
    val text: String,
    @SerialName("occurred_at") val occurredAt: String,
    @SerialName("captured_at") val capturedAt: String,
    val country: String,
    val language: String,
)

@Serializable
data class ConversationPayload(
    val key: String,
    @SerialName("is_group") val isGroup: Boolean,
    /** Group chats only. */
    val title: String? = null,
)

@Serializable
data class SenderPayload(
    val name: String? = null,
    val number: String? = null,
)

@Serializable
data class ItemAccepted(
    @SerialName("item_id") val itemId: String,
    val duplicate: Boolean = false,
)

@Serializable
data class DeviceSettingsPayload(
    val country: String,
    val language: String,
    @SerialName("trusted_person") val trustedPerson: TrustedPersonPayload?,
    val paused: Boolean,
    @SerialName("monitored_apps") val monitoredApps: List<String>,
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
