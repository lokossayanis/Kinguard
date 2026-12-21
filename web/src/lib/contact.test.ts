import assert from "node:assert/strict";
import { test } from "node:test";
import { privacyContact } from "./contact";

test("an email address or an https page is a contact", () => {
  assert.deepEqual(privacyContact(" privacy@example.org "), { href: "mailto:privacy@example.org", label: "privacy@example.org" });
  assert.equal(privacyContact("https://example.org/contact")?.href, "https://example.org/contact");
});

test("anything else is no contact, never a strange link", () => {
  for (const bad of [undefined, "", "soon", "javascript:alert(1)", "http://example.org", "a@b", "mailto:a@b.c?bcc=x@y.z"]) {
    assert.equal(privacyContact(bad), null, String(bad));
  }
});
