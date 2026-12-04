package io.github.lokossayanis.kinguard.capture

import java.security.MessageDigest
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

object Fingerprint {

    /**
     * Same message seen again in a re-posted notification -> same fingerprint -> not queued twice.
     * Computed on the device only; never sent.
     */
    fun of(message: CapturedMessage): String = sha256Hex(
        listOf(
            message.sourcePackage,
            message.conversationId,
            message.senderName.orEmpty(),
            message.senderNumber.orEmpty(),
            message.occurredAt.toString(),
            message.text,
        ).joinToString("\u001F"),
    )

    /**
     * Conversation key sent to the backend: lets it group the messages of one chat without
     * learning the chat id or the contact name. Keyed with a random per-device salt, so the
     * same chat on two phones gives two different keys.
     */
    fun conversationKey(salt: ByteArray, sourcePackage: String, conversationId: String): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(salt, "HmacSHA256"))
        return mac.doFinal("$sourcePackage\u001F$conversationId".toByteArray(Charsets.UTF_8)).toHex()
    }

    fun sha256Hex(value: String): String =
        MessageDigest.getInstance("SHA-256").digest(value.toByteArray(Charsets.UTF_8)).toHex()

    private fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it) }
}
