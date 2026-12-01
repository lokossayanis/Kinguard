package io.github.lokossayanis.kinguard.data.auth

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import androidx.core.content.edit
import android.security.keystore.KeyProperties
import java.security.KeyStore
import java.security.SecureRandom
import java.util.Base64
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Encrypts small secrets. The Android implementation keeps its key in the hardware-backed keystore. */
interface SecretBox {
    fun seal(plain: ByteArray): ByteArray
    fun open(sealed: ByteArray): ByteArray
}

/**
 * AES-256-GCM with a non-exportable key in AndroidKeyStore. Replaces the deprecated
 * androidx.security EncryptedSharedPreferences.
 */
class KeystoreSecretBox(private val alias: String = "kinguard_device_token_v1") : SecretBox {

    private fun key(): SecretKey {
        val ks = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
        (ks.getKey(alias, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE)
        generator.init(
            KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return generator.generateKey()
    }

    override fun seal(plain: ByteArray): ByteArray {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, key())
        return cipher.iv + cipher.doFinal(plain)
    }

    override fun open(sealed: ByteArray): ByteArray {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, sealed, 0, IV_SIZE))
        return cipher.doFinal(sealed, IV_SIZE, sealed.size - IV_SIZE)
    }

    private companion object {
        const val ANDROID_KEYSTORE = "AndroidKeyStore"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val IV_SIZE = 12
    }
}

data class Pairing(val deviceId: String, val token: String, val accountName: String?)

/** What the upload pipeline needs from the device identity. */
interface DeviceSession {
    fun pairing(): Pairing?
    fun conversationSalt(): ByteArray
    /** The backend answered 401/403: forget the token so the app asks to pair again. */
    fun onTokenRejected()
}

/**
 * Device token from pairing (encrypted at rest) and the random salt used to hash
 * conversation ids. Excluded from backups (see data_extraction_rules.xml).
 */
class DeviceCredentials(
    private val prefs: SharedPreferences,
    private val box: SecretBox,
    private val random: SecureRandom = SecureRandom(),
) : DeviceSession {
    constructor(context: Context) : this(
        context.getSharedPreferences("kinguard_device", Context.MODE_PRIVATE),
        KeystoreSecretBox(),
    )

    @Volatile private var cached: Pairing? = null

    private val _state by lazy { MutableStateFlow(pairing()) }

    /** Current pairing, updated on save, unpair and when the backend revokes the token. */
    val state: StateFlow<Pairing?> get() = _state.asStateFlow()

    override fun pairing(): Pairing? {
        cached?.let { return it }
        val deviceId = prefs.getString(K_DEVICE_ID, null) ?: return null
        val sealed = prefs.getString(K_TOKEN, null) ?: return null
        val token = try {
            String(box.open(Base64.getDecoder().decode(sealed)), Charsets.UTF_8)
        } catch (e: Exception) {
            // Keystore key lost (e.g. device restore): the token is unusable, pair again.
            clear()
            return null
        }
        return Pairing(deviceId, token, prefs.getString(K_ACCOUNT, null)).also { cached = it }
    }

    fun isPaired(): Boolean = pairing() != null

    fun save(pairing: Pairing) {
        val sealed = Base64.getEncoder().encodeToString(box.seal(pairing.token.toByteArray(Charsets.UTF_8)))
        prefs.edit {
            putString(K_DEVICE_ID, pairing.deviceId)
            putString(K_TOKEN, sealed)
            putString(K_ACCOUNT, pairing.accountName)
        }
        cached = pairing
        _state.value = pairing
    }

    override fun onTokenRejected() = clear()

    fun clear() {
        prefs.edit { remove(K_DEVICE_ID).remove(K_TOKEN).remove(K_ACCOUNT) }
        cached = null
        _state.value = null
    }

    /** 32 random bytes, created once per install, never sent. */
    override fun conversationSalt(): ByteArray {
        prefs.getString(K_SALT, null)?.let { return Base64.getDecoder().decode(it) }
        val salt = ByteArray(32).also(random::nextBytes)
        prefs.edit { putString(K_SALT, Base64.getEncoder().encodeToString(salt)) }
        return salt
    }

    private companion object {
        const val K_DEVICE_ID = "device_id"
        const val K_TOKEN = "device_token_sealed"
        const val K_ACCOUNT = "account_name"
        const val K_SALT = "conversation_salt"
    }
}
