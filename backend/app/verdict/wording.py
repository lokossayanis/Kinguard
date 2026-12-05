"""Fixed EN/FR text for verdicts and reason codes (#20, #37).

Everything a user reads about a verdict comes from this table: never from the model,
never with a link or markdown. Rules checked by tests: no "safe" / "sûr", no URL, no
markdown characters, every reason code the fusion can emit has a line here (or is
explicitly internal).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.verdict.fusion import FusedVerdict, Verdict

LANGUAGES = ("en", "fr")

TITLES: dict[Verdict, dict[str, str]] = {
    Verdict.SCAM_LIKELY: {"en": "Scam likely", "fr": "Arnaque probable"},
    Verdict.SUSPICIOUS: {"en": "Suspicious", "fr": "Suspect"},
    Verdict.NO_SIGNAL: {"en": "No signal detected", "fr": "Aucun signal détecté"},
}

# Under the title. NO_SIGNAL reminds that we only know what we have seen.
CAPTIONS: dict[Verdict, dict[str, str]] = {
    Verdict.SCAM_LIKELY: {
        "en": "Do not send money or any code. Call your trusted person.",
        "fr": "N'envoyez ni argent ni code. Appelez votre personne de confiance.",
    },
    Verdict.SUSPICIOUS: {
        "en": "Take your time and check before you act.",
        "fr": "Prenez votre temps et vérifiez avant d'agir.",
    },
    Verdict.NO_SIGNAL: {
        "en": "KinGuard found nothing, but it only knows what it has seen. Stay careful.",
        "fr": "KinGuard n'a rien trouvé, mais il ne connaît que ce qu'il a vu. Restez prudent.",
    },
}

REASONS: dict[str, dict[str, str]] = {
    "rule:fake_transaction": {
        "en": 'A "you received money" SMS came from an ordinary number, not from your operator.',
        "fr": "Un SMS « vous avez reçu de l'argent » vient d'un numéro ordinaire, pas de votre opérateur.",
    },
    "rule:deceptive_link": {
        "en": "A link is disguised or imitates another site.",
        "fr": "Un lien est déguisé ou imite un autre site.",
    },
    "reputation:malicious": {
        "en": "A link is on a list of known scam or malware sites.",
        "fr": "Un lien figure sur une liste de sites d'arnaque ou de virus connus.",
    },
    "reputation:suspicious": {
        "en": "A link was reported as doubtful by a security service.",
        "fr": "Un lien a été signalé comme douteux par un service de sécurité.",
    },
    "reader:degraded": {
        "en": "This message could not be fully analyzed.",
        "fr": "Ce message n'a pas pu être entièrement analysé.",
    },
    "reader:credential_request": {
        "en": "Someone asks for a PIN or a secret code. Never share it.",
        "fr": "On vous demande un code PIN ou un code secret. Ne le donnez jamais.",
    },
    "reader:unlock_fee": {
        "en": "You are asked to pay to unlock or withdraw money.",
        "fr": "On vous demande de payer pour débloquer ou retirer de l'argent.",
    },
    "reader:money_after_manipulation": {
        "en": "A request for money comes after pressure or a too-good offer.",
        "fr": "Une demande d'argent arrive après de la pression ou une offre trop belle.",
    },
    "reader:unrealistic_offer": {
        "en": "The offer is too good to be true.",
        "fr": "L'offre est trop belle pour être vraie.",
    },
    "reader:impersonation": {
        "en": "Someone may be pretending to be someone else.",
        "fr": "Quelqu'un se fait peut-être passer pour un autre.",
    },
    "reader:off_platform_move": {
        "en": "You are asked to move the conversation to another app.",
        "fr": "On vous demande de continuer la conversation sur une autre application.",
    },
    "reader:secrecy_request": {
        "en": "You are asked to keep this secret.",
        "fr": "On vous demande de garder le secret.",
    },
    "reader:threat": {
        "en": "The message uses threats or fear.",
        "fr": "Le message utilise la menace ou la peur.",
    },
    "reader:reversal_request": {
        "en": "Someone asks you to send back money. Check your balance in the official app first.",
        "fr": "On vous demande de renvoyer de l'argent. Vérifiez d'abord votre solde dans l'application officielle.",
    },
    "case:warn_user": {
        "en": "This conversation follows a scam pattern.",
        "fr": "Cette conversation suit le schéma d'une arnaque.",
    },
    "case:alert_trusted": {
        "en": "This conversation matches a scam at its final stage.",
        "fr": "Cette conversation correspond à une arnaque à son dernier stade.",
    },
}

# One line for all injection markers: the user does not need the detail.
INJECTION = {
    "en": "The message contains hidden instructions aimed at fooling a scam filter.",
    "fr": "Le message contient des instructions cachées pour tromper un filtre anti-arnaque.",
}

# Codes kept for the case log and the red team, never shown.
INTERNAL_PREFIXES = ("conflict:",)


@dataclass(frozen=True, slots=True)
class Rendered:
    title: str
    caption: str
    reasons: tuple[str, ...]


def reason_text(code: str, language: str) -> str | None:
    if code.startswith(INTERNAL_PREFIXES):
        return None
    if code.startswith("rule:injection:"):
        return INJECTION[language]
    entry = REASONS.get(code)
    return entry[language] if entry else None  # unknown code: say nothing rather than guess


def render(fused: FusedVerdict, language: str = "en") -> Rendered:
    if language not in LANGUAGES:
        language = "en"
    lines = (reason_text(code, language) for code in fused.reasons)
    return Rendered(
        TITLES[fused.verdict][language],
        CAPTIONS[fused.verdict][language],
        tuple(dict.fromkeys(line for line in lines if line)),
    )
