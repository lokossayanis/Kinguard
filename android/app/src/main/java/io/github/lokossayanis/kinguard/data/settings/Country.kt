package io.github.lokossayanis.kinguard.data.settings

/**
 * Countries offered in onboarding and settings. The code is sent to the backend: it sets the
 * default region for phone numbers and the scams used for drills.
 */
enum class Country(val code: String, val dialCode: String, val flag: String, val nameEn: String, val nameFr: String) {
    BENIN("BJ", "+229", "🇧🇯", "Benin", "Bénin"),
    TOGO("TG", "+228", "🇹🇬", "Togo", "Togo"),
    COTE_DIVOIRE("CI", "+225", "🇨🇮", "Côte d'Ivoire", "Côte d'Ivoire"),
    SENEGAL("SN", "+221", "🇸🇳", "Senegal", "Sénégal"),
    BURKINA_FASO("BF", "+226", "🇧🇫", "Burkina Faso", "Burkina Faso"),
    CAMEROON("CM", "+237", "🇨🇲", "Cameroon", "Cameroun"),
    NIGERIA("NG", "+234", "🇳🇬", "Nigeria", "Nigeria"),
    GHANA("GH", "+233", "🇬🇭", "Ghana", "Ghana"),
    KENYA("KE", "+254", "🇰🇪", "Kenya", "Kenya"),
    FRANCE("FR", "+33", "🇫🇷", "France", "France"),
    ;

    fun displayName(french: Boolean): String = if (french) nameFr else nameEn

    companion object {
        val DEFAULT = BENIN
        fun fromCode(code: String): Country = entries.firstOrNull { it.code == code } ?: DEFAULT
    }
}

object PhoneNumbers {
    /**
     * Normalizes a number typed or picked by the user to an international form.
     * Benin moved to 10-digit numbers starting with 01 in Nov 2024, and the 0 is kept after +229:
     * "01 97 00 00 00" -> "+2290197000000", old "97 00 00 00" -> "+2290197000000".
     * Elsewhere the trunk 0 is dropped: "024 123 4567" in Ghana -> "+233241234567".
     * "00229..." -> "+229..."; "+229 ..." kept. Returns null when it cannot be a phone number.
     * The backend re-validates it.
     */
    fun normalize(input: String, country: Country): String? {
        val trimmed = input.trim()
        if (trimmed.isEmpty()) return null
        val digits = trimmed.filter { it.isDigit() }
        val international = when {
            trimmed.startsWith("+") -> "+$digits"
            digits.startsWith("00") -> "+" + digits.removePrefix("00")
            country == Country.BENIN && digits.length == 8 -> country.dialCode + "01" + digits
            country == Country.BENIN -> country.dialCode + digits
            else -> country.dialCode + digits.removePrefix("0")
        }
        val count = international.count { it.isDigit() }
        return if (count in 8..15) international else null
    }
}
