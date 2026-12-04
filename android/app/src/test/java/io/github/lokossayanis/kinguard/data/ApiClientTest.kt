package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.api.DeviceInfo
import io.github.lokossayanis.kinguard.data.api.PairRequest
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ApiClientTest {
    private val server = MockWebServer()
    private val request = PairRequest("123456", DeviceInfo("Tecno Spark 20", 34, "0.1.0", "fr-BJ"))

    @Before fun setUp() = server.start()

    @After fun tearDown() = server.close()

    private fun client(base: String = server.url("/api/").toString()) = ApiClient(baseUrl = { base })

    @Test fun `pairing returns the device token`() = runTest {
        server.enqueue(MockResponse.Builder().code(201).body("""{"device_id":"d1","device_token":"t1","account_name":"Victor","extra":1}""").build())
        val r = client().pair(request)
        assertTrue(r is ApiResult.Ok)
        assertEquals("t1", (r as ApiResult.Ok).value.deviceToken)
        val recorded = server.takeRequest()
        assertEquals("/api/pair", recorded.url.encodedPath)
        assertTrue(recorded.body!!.utf8().contains("\"os_version\":34"))
    }

    @Test fun `a wrong code is a rejection with the backend error code`() = runTest {
        server.enqueue(MockResponse.Builder().code(400).body("""{"error":{"code":"invalid_code"}}""").build())
        val r = client().pair(request) as ApiResult.Failure
        assertEquals(ApiResult.Kind.REJECTED, r.kind)
        assertEquals("invalid_code", r.errorCode)
        assertEquals(false, r.isRetryable)
    }

    @Test fun `rate limiting is retryable and carries Retry-After`() = runTest {
        server.enqueue(MockResponse.Builder().code(429).addHeader("Retry-After", "30").build())
        val r = client().pair(request) as ApiResult.Failure
        assertEquals(ApiResult.Kind.RATE_LIMITED, r.kind)
        assertEquals(30L, r.retryAfterSeconds)
        assertTrue(r.isRetryable)
    }

    @Test fun `an unreachable server is a network failure`() = runTest {
        val r = client("http://127.0.0.1:1/").pair(request) as ApiResult.Failure
        assertEquals(ApiResult.Kind.NETWORK, r.kind)
    }

    @Test fun `an invalid base url is a config failure`() = runTest {
        val r = client("not a url").pair(request) as ApiResult.Failure
        assertEquals(ApiResult.Kind.CONFIG, r.kind)
    }

    @Test fun `a malformed success body is a server failure`() = runTest {
        server.enqueue(MockResponse.Builder().code(200).body("<html>proxy</html>").build())
        val r = client().pair(request) as ApiResult.Failure
        assertEquals(ApiResult.Kind.SERVER, r.kind)
    }
}
