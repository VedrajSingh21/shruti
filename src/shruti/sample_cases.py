"""Public fictional seed cases for the local lab; never treated as reviewed evidence."""

from __future__ import annotations

from .models import Assertion, Sentence

# Public educational inputs, independent of the organizer-private research draft.
# Identifiers refer only to fictional sample records, never phone or account numbers.
EXAMPLES = (
    (
        "EX02",
        (
            (
                "date",
                "payment_deadline",
                "2027-02-18",
                None,
                ["भुगतान की आखिरी तारीख", "payment की due date"],
            ),
        ),
        {
            "baseline": "भुगतान की आखिरी तारीख अठारह फरवरी दो हज़ार सत्ताईस है।",
            "number_format": "भुगतान की आखिरी तारीख 18/02/2027 है।",
            "script": "भुगतान की आखिरी तारीख १८ फरवरी २०२७ है।",
            "code_mix": "payment की due date 18 फरवरी 2027 है।",
        },
    ),
    (
        "EX03",
        (("time", "appointment_time", "14:30", None, ["आपकी अपॉइंटमेंट", "आपकी appointment"]),),
        {
            "baseline": "आपकी अपॉइंटमेंट दोपहर दो बजकर तीस मिनट पर है।",
            "number_format": "आपकी अपॉइंटमेंट 14:30 पर है।",
            "script": "आपकी अपॉइंटमेंट १४:३० पर है।",
            "code_mix": "आपकी appointment 14:30 पर है।",
        },
    ),
    (
        "EX04",
        (("identifier", "fictional_reference", "00176", None, ["रेफरेंस नंबर", "reference number"]),),
        {
            "baseline": "इस काल्पनिक रिकॉर्ड का रेफरेंस नंबर शून्य शून्य एक सात छह है।",
            "number_format": "इस काल्पनिक रिकॉर्ड का रेफरेंस नंबर 00176 है।",
            "script": "इस काल्पनिक रिकॉर्ड का रेफरेंस नंबर ००१७६ है।",
            "code_mix": "इस काल्पनिक रिकॉर्ड का reference number 00176 है।",
        },
    ),
    (
        "EX05",
        (("identifier", "fictional_practice_code", "6032", None, ["अभ्यास कोड", "practice code"]),),
        {
            "baseline": "काल्पनिक अभ्यास कोड छह शून्य तीन दो है।",
            "number_format": "काल्पनिक अभ्यास कोड 6032 है।",
            "script": "काल्पनिक अभ्यास कोड ६०३२ है।",
            "code_mix": "काल्पनिक practice code 6032 है।",
        },
    ),
    (
        "EX07",
        (
            (
                "measurement",
                "fictional_sample_mass",
                "0.75",
                "mg",
                ["लेबल पर मात्रा", "label पर मात्रा"],
            ),
        ),
        {
            "baseline": "काल्पनिक प्रयोगशाला नमूने के लेबल पर मात्रा शून्य दशमलव सात पाँच मिलीग्राम है।",
            "number_format": "काल्पनिक प्रयोगशाला नमूने के लेबल पर मात्रा 0.75 मिलीग्राम है।",
            "script": "काल्पनिक प्रयोगशाला नमूने के लेबल पर मात्रा ०.७५ मिलीग्राम है।",
            "abbreviation": "काल्पनिक प्रयोगशाला नमूने के लेबल पर मात्रा 0.75 mg है।",
        },
    ),
    (
        "EX08",
        (("measurement", "parcel_weight", "3.25", "kg", ["पार्सल का वज़न", "parcel का weight"]),),
        {
            "baseline": "पार्सल का वज़न तीन दशमलव दो पाँच किलोग्राम है।",
            "number_format": "पार्सल का वज़न 3.25 किलोग्राम है।",
            "abbreviation": "पार्सल का वज़न 3.25 kg है।",
            "code_mix": "parcel का weight 3.25 किलोग्राम है।",
        },
    ),
    (
        "EX09",
        (("currency", "fictional_charge", "12.07", "INR", ["काल्पनिक शुल्क", "fictional charge"]),),
        {
            "baseline": "काल्पनिक शुल्क बारह रुपये सात पैसे है।",
            "number_format": "काल्पनिक शुल्क ₹12.07 है।",
            "script": "काल्पनिक शुल्क ₹१२.०७ है।",
            "code_mix": "fictional charge ₹12.07 है।",
        },
    ),
    (
        "EX10",
        (
            ("acronym", "installment_acronym", "EMI", None, ["ई एम आई", "ईएमआई", "EMI"]),
            ("currency", "emi_amount", "1800", "INR", ["ई एम आई", "ईएमआई", "EMI"]),
        ),
        {
            "baseline": "ई एम आई अठारह सौ रुपये है।",
            "number_format": "ई एम आई ₹1800 है।",
            "abbreviation": "EMI अठारह सौ रुपये है।",
            "script": "ई एम आई ₹१८०० है।",
        },
    ),
)


def public_examples() -> list[Sentence]:
    return [
        Sentence(
            case_id=case,
            representation=rep,
            text=text,
            assertions=[
                Assertion(
                    type=kind, target_role=role, expected=expected, unit=unit, anchors=anchors
                )
                for kind, role, expected, unit, anchors in assertions
            ],
        )
        for case, assertions, representations in EXAMPLES
        for rep, text in representations.items()
    ]
