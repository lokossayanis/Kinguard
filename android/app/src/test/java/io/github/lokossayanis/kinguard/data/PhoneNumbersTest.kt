package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.data.settings.Country
import io.github.lokossayanis.kinguard.data.settings.PhoneNumbers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PhoneNumbersTest {
    @Test fun `benin numbers keep the 01 prefix`() {
        assertEquals("+2290197000000", PhoneNumbers.normalize("01 97 00 00 00", Country.BENIN))
        assertEquals("+2290197000000", PhoneNumbers.normalize("97 00 00 00", Country.BENIN))
        assertEquals("+2290197000000", PhoneNumbers.normalize("+229 01 97 00 00 00", Country.BENIN))
        assertEquals("+2290197000000", PhoneNumbers.normalize("00229 0197000000", Country.BENIN))
    }

    @Test fun `trunk zero is dropped elsewhere`() {
        assertEquals("+233241234567", PhoneNumbers.normalize("024 123 4567", Country.GHANA))
        assertEquals("+2348031234567", PhoneNumbers.normalize("0803 123 4567", Country.NIGERIA))
    }

    @Test fun `garbage is refused`() {
        assertNull(PhoneNumbers.normalize("", Country.BENIN))
        assertNull(PhoneNumbers.normalize("12", Country.BENIN))
        assertNull(PhoneNumbers.normalize("+1234567890123456789", Country.BENIN))
    }
}
