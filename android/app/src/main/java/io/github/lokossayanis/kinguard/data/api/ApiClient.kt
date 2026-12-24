package io.github.lokossayanis.kinguard.data.api

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.concurrent.TimeUnit

sealed interface ApiResult<out T> {
    data class Ok<T>(val value: T) : ApiResult<T>

    data class Failure(
        val kind: Kind,
        val httpStatus: Int? = null,
        val errorCode: String? = null,
        val retryAfterSeconds: Long? = null,
    ) : ApiResult<Nothing> {
        /** Whether sending the same request later can succeed. */
        val isRetryable: Boolean get() = kind == Kind.NETWORK || kind == Kind.SERVER || kind == Kind.RATE_LIMITED
    }

    enum class Kind {
        /** 401/403: the device token is unknown or revoked; the phone must pair again. */
        AUTH,
        /** Other 4xx: this request will never be accepted as is. */
        REJECTED,
        RATE_LIMITED,
        SERVER,
        NETWORK,
        /** No valid server address configured. */
        CONFIG,
    }
}

/**
 * Minimal HTTP client for the KinGuard backend. No Retrofit: a few endpoints do not need it.
 * [baseUrl] is read on every call so a debug tester can change the server address at runtime.
 */
class ApiClient(
    private val baseUrl: () -> String,
    private val http: OkHttpClient = defaultHttpClient(),
    private val json: Json = DefaultJson,
) {

    suspend fun pair(request: PairRequest): ApiResult<PairResponse> =
        call("pair", "POST", token = null, body = encode(PairRequest.serializer(), request), out = PairResponse.serializer())

    suspend fun updateSettings(token: String, settings: DeviceSettingsPayload): ApiResult<Unit> =
        call("devices/me/settings", "PUT", token, body = encode(DeviceSettingsPayload.serializer(), settings), out = null)

    suspend fun unpair(token: String): ApiResult<Unit> =
        call("devices/me", "DELETE", token, body = null, out = null)

    /** `POST /reports`. 201 new, 200 a retry of a report the server already has. */
    suspend fun report(token: String, payload: ReportPayload): ApiResult<ReportResponse> =
        call("reports", "POST", token, body = encode(ReportPayload.serializer(), payload), out = ReportResponse.serializer())

    /** State and ETA of an incident this phone reported. */
    suspend fun myIncident(token: String, incidentId: String): ApiResult<MyIncidentResponse> =
        call("devices/me/incidents/$incidentId", "GET", token, body = null, out = MyIncidentResponse.serializer())

    /** `POST /incidents/{id}/positions`: 404 once the incident is over. */
    suspend fun sendPosition(token: String, incidentId: String, position: PositionPayload): ApiResult<Unit> =
        call("incidents/$incidentId/positions", "POST", token, body = encode(PositionPayload.serializer(), position), out = null)

    private fun <T> encode(serializer: KSerializer<T>, value: T): RequestBody =
        json.encodeToString(serializer, value).toRequestBody(JSON_MEDIA)

    @Suppress("UNCHECKED_CAST")
    private suspend fun <T> call(
        path: String,
        method: String,
        token: String?,
        body: RequestBody?,
        out: KSerializer<T>?,
        idempotencyKey: String? = null,
    ): ApiResult<T> = withContext(Dispatchers.IO) {
        val url = resolve(path) ?: return@withContext ApiResult.Failure(ApiResult.Kind.CONFIG)
        val request = Request.Builder()
            .url(url)
            .method(method, body)
            .header("Accept", "application/json")
            .apply {
                token?.let { header("Authorization", "Bearer $it") }
                idempotencyKey?.let { header("Idempotency-Key", it) }
            }
            .build()
        try {
            http.newCall(request).execute().use { response ->
                val text = response.body.string()
                if (response.isSuccessful) {
                    if (out == null) return@use ApiResult.Ok(Unit as T)
                    return@use try {
                        ApiResult.Ok(json.decodeFromString(out, text))
                    } catch (e: IllegalArgumentException) {
                        ApiResult.Failure(ApiResult.Kind.SERVER, response.code, "bad_response")
                    }
                }
                val errorCode = runCatching { json.decodeFromString(ErrorEnvelope.serializer(), text).error.code }.getOrNull()
                val kind = when (response.code) {
                    401, 403 -> ApiResult.Kind.AUTH
                    408 -> ApiResult.Kind.NETWORK
                    429 -> ApiResult.Kind.RATE_LIMITED
                    in 400..499 -> ApiResult.Kind.REJECTED
                    else -> ApiResult.Kind.SERVER
                }
                ApiResult.Failure(kind, response.code, errorCode, response.header("Retry-After")?.toLongOrNull())
            }
        } catch (e: IOException) {
            ApiResult.Failure(ApiResult.Kind.NETWORK)
        }
    }

    private fun resolve(path: String): HttpUrl? {
        val base = baseUrl().trim().trimEnd('/').toHttpUrlOrNull() ?: return null
        return base.newBuilder().addPathSegments(path).build()
    }

    companion object {
        private val JSON_MEDIA = "application/json; charset=utf-8".toMediaType()

        val DefaultJson = Json {
            ignoreUnknownKeys = true
            // Nulls are sent explicitly: "trusted_person": null means "remove it".
            explicitNulls = true
            encodeDefaults = true
        }

        fun defaultHttpClient(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .writeTimeout(15, TimeUnit.SECONDS)
            .callTimeout(25, TimeUnit.SECONDS)
            .build()
    }
}
