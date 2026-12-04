package io.github.lokossayanis.kinguard.capture

import java.text.Normalizer
import java.util.Locale

/**
 * Drops what must never leave the phone (one-time codes) and what carries no signal
 * (system notices, media placeholders). Everything else is kept: a scammer's message asking
 * "send me the code you received" must reach the backend, so codes are only handled in SMS.
 *
 * Mobile money SMS are never dropped, even when they contain the word "code": a fake
 * "you received 50 000 FCFA" SMS is the trigger of the fast path. Codes inside them are masked.
 */
object MessageFilter {

    enum class Verdict { KEEP, DROP_OTP, DROP_NOISE }

    data class Result(val verdict: Verdict, val message: CapturedMessage?)

    fun apply(message: CapturedMessage): Result {
        if (isNoise(message.text)) return Result(Verdict.DROP_NOISE, null)
        if (message.app != MonitoredApp.SMS) return Result(Verdict.KEEP, message)
        if (isOneTimeCode(message.text)) return Result(Verdict.DROP_OTP, null)
        val masked = maskCodes(message.text)
        return Result(Verdict.KEEP, if (masked == message.text) message else message.copy(text = masked))
    }

    /**
     * A verification, login or withdrawal code SMS that is not about money.
     * Android 15+ already hides most of them from notification listeners; this covers older phones.
     */
    fun isOneTimeCode(text: String): Boolean {
        val lower = text.lowercase(Locale.ROOT)
        if (MONEY_WORDS.containsMatchIn(lower)) return false
        val hasKeyword = OTP_KEYWORDS.any { it in lower }
        return hasKeyword && OTP_TOKEN.containsMatchIn(text)
    }

    /** "code de retrait : 4821" -> "code de retrait : ••••". Transaction references are untouched. */
    fun maskCodes(text: String): String =
        CODE_AFTER_KEYWORD.replace(text) { m -> m.groupValues[1] + "•".repeat(m.groupValues[2].length) }

    fun isNoise(text: String): Boolean {
        val key = normalize(text)
        if (key.isEmpty()) return true
        if (key in NOISE_EXACT) return true
        return NOISE_PATTERNS.any { it.matches(key) }
    }

    /** Lowercase, no accents, no emoji or punctuation, no "(0:12)" durations, single spaces. */
    internal fun normalize(text: String): String {
        val noDuration = text.replace(Regex("\\(\\s*\\d{1,2}:\\d{2}\\s*\\)"), " ")
        val decomposed = Normalizer.normalize(noDuration, Normalizer.Form.NFD)
        val sb = StringBuilder()
        for (c in decomposed.lowercase(Locale.ROOT)) {
            when {
                Character.getType(c) == Character.NON_SPACING_MARK.toInt() -> Unit
                c.isLetterOrDigit() -> sb.append(c)
                else -> sb.append(' ')
            }
        }
        return sb.toString().replace(Regex("\\s+"), " ").trim()
    }

    private val OTP_KEYWORDS = listOf(
        "code", "otp", "one-time", "one time", "passcode", "password", "mot de passe", "pin",
        "verification", "vérification", "authentication", "authentification",
        "do not share", "don't share", "ne le partagez", "ne partagez", "ne communiquez",
    )

    private val MONEY_WORDS = Regex(
        "fcfa|f cfa|xof|\\bcfa\\b|\\bxaf\\b|usdt|\\$|€|\\beur\\b|\\busd\\b|montant|amount|solde|balance|" +
            "transfert|transfer|re[çc]u|received|envoy[ée]|sent|retrait|withdraw|d[ée]p[ôo]t|deposit|momo|mobile money",
    )

    /** 4 to 8 digits, "123-456" (WhatsApp) or "G-123456" (Google). */
    private val OTP_TOKEN = Regex("(?<![\\d])(?:[A-Z]-)?\\d{3}[- ]?\\d{1,5}(?![\\d])")

    private val CODE_AFTER_KEYWORD = Regex(
        "(?i)((?:code|pin|otp|mot de passe|password|passcode)(?:\\s+(?:de\\s+)?(?:retrait|secret|confirmation|v[ée]rification|verification|validation))?\\s*(?:is|est|:|=|-)?\\s*)(\\d{4,8})(?!\\d)",
    )

    private val NOISE_EXACT = setOf(
        // media placeholders (EN / FR)
        "photo", "video", "gif", "sticker", "autocollant", "document", "audio", "voice message",
        "message vocal", "contact", "location", "live location", "position", "position en direct",
        "image", "fichier", "file",
        // calls
        "missed voice call", "missed video call", "appel vocal manque", "appel video manque",
        "incoming voice call", "incoming video call", "appel vocal entrant", "appel video entrant",
        "calling", "ringing", "appel en cours", "sonnerie",
        // system notices
        "this message was deleted", "ce message a ete supprime", "you deleted this message",
        "checking for new messages", "recherche de nouveaux messages",
        "whatsapp web is currently active", "whatsapp web est actuellement actif",
        "sensitive notification content hidden", "contenu de notification sensible masque",
        "waiting for this message", "en attente de ce message",
    )

    private val NOISE_PATTERNS = listOf(
        Regex("^\\d+ (new |unread )?messages?( from \\d+ chats?)?$"),
        Regex("^\\d+ (nouveaux |non lus )?messages?( non lus)?( (de|dans) \\d+ (discussions?|conversations?))?$"),
        Regex("^(photo|video|document|audio|image|fichier) \\d+$"),
    )
}
