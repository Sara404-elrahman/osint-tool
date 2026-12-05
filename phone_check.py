import sys
import json
import phonenumbers
from phonenumbers import carrier, geocoder, timezone

REGION = "EG"

TYPE_NAMES = {
    0: "FIXED_LINE",
    1: "MOBILE",
    2: "FIXED_LINE_OR_MOBILE",
    3: "TOLL_FREE",
    4: "PREMIUM_RATE",
    5: "SHARED_COST",
    6: "VOIP",
    7: "PERSONAL_NUMBER",
    8: "PAGER",
    9: "UAN",
    10: "VOICEMAIL",
    -1: "UNKNOWN",
}


def analyze(raw):
    try:
        num = phonenumbers.parse(raw, REGION)
    except phonenumbers.NumberParseException:
        print("Invalid phone number")
        return None

    result = {
        "input": raw,
        "valid": phonenumbers.is_valid_number(num),
        "possible": phonenumbers.is_possible_number(num),
        "e164": phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164),
        "international": phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        "country": phonenumbers.region_code_for_number(num),
        "carrier": carrier.name_for_number(num, "en"),
        "geo": geocoder.description_for_number(num, "en"),
        "timezones": list(timezone.time_zones_for_number(num)),
        "type": TYPE_NAMES.get(phonenumbers.number_type(num), "UNKNOWN"),
    }
    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python phone_check.py +201012345678")
        sys.exit(1)

    res = analyze(sys.argv[1])
    if res:
        for key, value in res.items():
            print(key.ljust(14), value)
        with open("phone_results.json", "w") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        print("saved phone_results.json")
