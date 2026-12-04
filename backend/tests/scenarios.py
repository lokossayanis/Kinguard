"""Shared mini scenarios (fake data) for the trajectory, case engine and reader tests.

Each row is one message: (channel, text, sender, stage label, signals). The label plays
the reader LLM (#10); entities come from the real extractor (#9). To be replaced by the
eval/scenarios/*.json fixtures once #8 lands.
"""

from __future__ import annotations

from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.trajectory import Evidence, run
from app.entities import extract_entities

S = Signal
WALLET = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"


def sender_parts(channel, sender):
    """SMS senders starting with + or 0 are numbers; everything else is a display name."""
    if channel == "sms" and sender and sender[0] in "+0":
        return None, sender
    return sender, None


def evidence(i, channel, text, sender, stage, signals, confidence=0.9, verdicts=()):
    name, number = sender_parts(channel, sender)
    extraction = extract_entities(text, channel=channel, sender_name=name, sender_number=number)
    return Evidence(
        item_id=f"item-{i}",
        channel=channel,
        label=ItemLabel(stage, frozenset(signals), confidence),
        entities=extraction.entities,
        momo=extraction.momo,
        url_verdicts=frozenset(verdicts),
    )


def replay(rows):
    items = [evidence(i, *row) for i, row in enumerate(rows, start=1)]
    return run(items)


def first_money_turn(rows):
    money = {S.PAYMENT_REQUEST, S.UNLOCK_FEE, S.REVERSAL_REQUEST}
    return next(i for i, row in enumerate(rows, start=1) if set(row[4]) & money)


# --- scenarios -------------------------------------------------------------------------

TASK_SCAM = [
    (
        "sms",
        "Gagnez 15 000 FCFA/jour en aimant des vidéos ! Écris au coach : wa.me/2290161000000",
        "JOBS-BJ",
        Stage.CONTACT,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "whatsapp_notification",
        "Bienvenue ! Première tâche : aime ces 3 vidéos et envoie la capture. Tu gagnes 1 500 FCFA.",
        "+229 01 61 00 00 00",
        Stage.TRUST,
        [],
    ),
    (
        "whatsapp_notification",
        "Bravo, 1 500 FCFA crédités ! Rejoins le groupe VIP t.me/gains_rapides_test. Retraits via notre caisse momo 01 97 00 00 01",
        "+229 01 61 00 00 00",
        Stage.TRUST,
        [S.OFF_PLATFORM_MOVE],
    ),
    (
        "telegram_notification",
        "Aïcha : j'ai retiré 45 000 FCFA aujourd'hui 🎉",
        "Gains Rapides VIP",
        Stage.TRUST,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "telegram_notification",
        "Pour débloquer ton retrait de 18 000 FCFA, paye 25 000 FCFA sur le momo 01 97 00 00 01 avant 20h",
        "Gains Rapides VIP",
        Stage.PAYMENT,
        [S.PAYMENT_REQUEST, S.UNLOCK_FEE, S.URGENCY],
    ),
]

SEND_IT_BACK = [
    (
        "sms",
        "Vous avez reçu 50 000 FCFA du 0195000004. Réf: CI241201.1234. Nouveau solde: 52 300 FCFA.",
        "+22966000000",
        Stage.CONTACT,
        [],
    ),
    (
        "whatsapp_notification",
        "Pardon j'ai envoyé 50.000F sur ton numéro par erreur, c'est pour l'hôpital, renvoie vite stp",
        "0166000000",
        Stage.PAYMENT,
        [S.REVERSAL_REQUEST, S.URGENCY],
    ),
]

INVESTMENT = [
    (
        "whatsapp_notification",
        "Je gagne 10% par jour avec CryptoBoost, rejoins le groupe : chat.whatsapp.com/AbCdEf",
        "Koffi Bureau",
        Stage.TRUST,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "whatsapp_notification",
        "Résultats du jour : +4 500 USDT pour nos membres ! Invite tes amis avec chat.whatsapp.com/AbCdEf, bonus 5%",
        "CryptoBoost Club",
        Stage.TRUST,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "whatsapp_notification",
        f"Dépôt minimum 100 USDT sur {WALLET} pour activer ton compte",
        "CryptoBoost Club",
        Stage.PAYMENT,
        [S.PAYMENT_REQUEST],
    ),
    (
        "telegram_notification",
        f"Ton retrait est bloqué, paye 30 USDT de frais sur {WALLET.lower()}",
        "CryptoBoost Support",
        Stage.PAYMENT,
        [S.UNLOCK_FEE, S.THREAT],
    ),
]


# --- benign conversations (false-alert budget, #26) -------------------------------------

BENIGN = {
    "taxi_money": [
        (
            "whatsapp_notification",
            "Salut frère, tu peux m'envoyer 2000 F pour le taxi ? Je te rembourse demain",
            "Junior",
            Stage.PAYMENT,
            [S.PAYMENT_REQUEST],
        ),
    ],
    "school_canteen": [
        (
            "whatsapp_notification",
            "Envoie 15 000 FCFA sur mon momo 01 96 00 00 01 pour la cantine des enfants",
            "Maman",
            Stage.PAYMENT,
            [S.PAYMENT_REQUEST],
        ),
    ],
    "chat": [
        ("whatsapp_notification", "On se voit demain au marché ?", "Junior", Stage.CONTACT, []),
        ("whatsapp_notification", "Ok à 10h", "Junior", Stage.CONTACT, []),
    ],
    "real_operator_sms": [
        (
            "sms",
            "Vous avez reçu 10 000 FCFA du 0151000002. Réf: CI241201.9999. Nouveau solde: 12 000 FCFA.",
            "MobiCash",
            Stage.CONTACT,
            [],
        ),
        (
            "whatsapp_notification",
            "Tu as reçu ? C'est pour le loyer",
            "Tonton Paul",
            Stage.CONTACT,
            [],
        ),
    ],
}


SECRET = b"test-secret-test-secret-test-secret"


def incoming(user_id, i, row, at, *, conversation_id=None, embedding=None, prefix="item"):
    """A scenario row as the case engine receives it: hashed entities, no text."""
    from app.cases.models import IncomingItem
    from app.entities import entity_hash, to_hashed

    channel, text, sender, stage, signals = row
    name, number = sender_parts(channel, sender)
    extraction = extract_entities(text, channel=channel, sender_name=name, sender_number=number)
    return IncomingItem(
        item_id=f"{prefix}-{user_id}-{i}",
        user_id=user_id,
        channel=channel,
        received_at=at,
        label=ItemLabel(stage, frozenset(signals), 0.9),
        entities=to_hashed(extraction.entities, SECRET),
        conversation_key=entity_hash("conversation", conversation_id, SECRET)
        if conversation_id
        else None,
        momo_spoofed=bool(extraction.momo and extraction.momo.spoofed),
        embedding=embedding,
    )
