from decimal import Decimal

from shruti.models import Assertion
from shruti.normalize import classify_number, identifier, screen


def check(t, typ, expected, anchors, unit=None):
    a = Assertion(type=typ, expected=expected, target_role="target", anchors=anchors, unit=unit)
    return screen(t, [a]).results[0]


def test_money_exact_and_distractor():
    for phrase in ("₹1,05,000", "₹1.05 लाख", "एक लाख पाँच हजार रुपये", "१०५००० रुपये"):
        assert (
            check(
                "पिछली किस्त 150000 रुपये थी, लेकिन आपकी किस्त " + phrase + " है",
                "currency",
                "105000",
                ["आपकी किस्त"],
                "INR",
            ).status
            == "automated_pass"
        )
    assert (
        check(
            "पिछली किस्त ₹105000 थी, लेकिन आपकी किस्त ₹150000 है",
            "currency",
            "105000",
            ["आपकी किस्त"],
            "INR",
        ).status
        == "suspected_mismatch"
    )
    assert (
        check("पिछली किस्त ₹105000 थी", "currency", "105000", ["आपकी किस्त"], "INR").status
        == "unresolved_evaluation"
    )
    assert (
        check("आपकी किस्त ₹105000 या ₹150000 है", "currency", "105000", ["आपकी किस्त"], "INR").status
        == "unresolved_evaluation"
    )


def test_paise_exact():
    assert (
        check("आपके खाते से पचास रुपये पाँच पैसे कटे हैं", "currency", "50.05", ["आपके खाते से"], "INR").observed
        == "50.05"
    )
    assert (
        check("आपके खाते से ₹50.50 कटे", "currency", "50.05", ["आपके खाते से"], "INR").status
        == "suspected_mismatch"
    )


def test_identifier_preserves_zero_and_context():
    assert identifier("शून्य एक दो तीन चार") == "01234"
    assert identifier("१ २ ३ ४") == "1234"
    assert identifier("एक सौ चौबीस") is None
    assert (
        check(
            "आपका ऑर्डर नंबर 2079 है और ओटीपी चार शून्य सात नौ है", "identifier", "4079", ["ओटीपी", "otp"]
        ).status
        == "automated_pass"
    )
    assert (
        check("आपका रेफरेंस नंबर 1234 है", "identifier", "01234", ["रेफरेंस नंबर"]).status
        == "suspected_mismatch"
    )
    assert check("रुपये 01234", "identifier", "01234", ["रेफरेंस नंबर"]).status == "unresolved_evaluation"


def test_date_explicit_locale():
    assert (
        check("आखिरी तारीख 03/01/2027 है", "date", "2027-01-03", ["आखिरी तारीख"]).status
        == "automated_pass"
    )
    assert (
        check(
            "आखिरी तारीख तीन जनवरी दो हजार सत्ताईस है", "date", "2027-01-03", ["आखिरी तारीख"]
        ).status
        == "automated_pass"
    )
    assert (
        check("आखिरी तारीख 01/03/2027 है", "date", "2027-01-03", ["आखिरी तारीख"]).status
        == "suspected_mismatch"
    )
    assert (
        check("आखिरी तारीख 31/02/2027 है", "date", "2027-01-03", ["आखिरी तारीख"]).status
        == "unresolved_evaluation"
    )


def test_time_requires_daypart():
    assert (
        check("अपॉइंटमेंट शाम सात बजकर पैंतालीस मिनट है", "time", "19:45", ["अपॉइंटमेंट"]).status
        == "automated_pass"
    )
    assert check("अपॉइंटमेंट सुबह 7:45 है", "time", "19:45", ["अपॉइंटमेंट"]).status == "suspected_mismatch"
    assert check("अपॉइंटमेंट 7:45 है", "time", "19:45", ["अपॉइंटमेंट"]).status == "unresolved_evaluation"


def test_measurement_no_rounding_or_conversion():
    assert (
        check("मात्रा शून्य दशमलव पाँच मिलीग्राम है", "measurement", "0.5", ["मात्रा"], "mg").status
        == "automated_pass"
    )
    assert (
        check("मात्रा 5 mg है", "measurement", "0.5", ["मात्रा"], "mg").status == "suspected_mismatch"
    )
    assert (
        check("मात्रा .5 kg है", "measurement", "0.5", ["मात्रा"], "mg").status == "suspected_mismatch"
    )
    assert (
        check("वज़न 2.05 किलोग्राम है", "measurement", "2.05", ["वज़न"], "kg").status
        == "automated_pass"
    )


def test_acronym_and_amount_independent():
    a = Assertion(type="acronym", expected="EMI", target_role="acronym", anchors=["ई एम आई", "emi"])
    b = Assertion(
        type="currency",
        expected="2500",
        target_role="emi_amount",
        unit="INR",
        anchors=["ई एम आई", "ईएमआई", "emi"],
    )
    r = screen("प्रोसेसिंग फीस ₹250 थी और आपकी ई एम आई ₹2500 है", [a, b])
    assert r.status == "automated_pass"
    assert screen("ई एम आई ₹250 है", [a, b]).status == "suspected_mismatch"


def test_invalid_grouping_and_cardinals():
    assert classify_number("1,2,3") is None
    assert classify_number("एक सौ पाँच") == Decimal(105)
    assert classify_number("एक लाख पाँच हजार") == Decimal(105000)
