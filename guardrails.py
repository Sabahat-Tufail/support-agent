import re

PHONE = re.compile(r"(?<!\d)(?:\+92|0092|92|0)[ -]?3\d{2}(?:[ -]?\d){7}(?!\d)")
CARD = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")


def mask_private(text):
    text = PHONE.sub("[PHONE]", text)
    text = CARD.sub("[CARD]", text)
    return text


def find_phone(text):
    match = PHONE.search(text)
    return match.group() if match else None


if __name__ == "__main__":
    tests = [
        ("call me 03001234567", "call me [PHONE]"),
        ("number 0300-1234567 hai", "number [PHONE] hai"),
        ("+92 300 1234567", "[PHONE]"),
        ("card 4111 1111 1111 1111", "card [CARD]"),
        ("card 4111111111111111 pls", "card [CARD] pls"),
        ("order 1001 price 300", "order 1001 price 300"),
        ("order 1002, call 03001234567", "order 1002, call [PHONE]"),
    ]
    for text, expected in tests:
        result = mask_private(text)
        print("PASS" if result == expected else "FAIL", "|", result)
