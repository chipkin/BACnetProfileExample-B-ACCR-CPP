#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""B-ACCR Wire Test: a presented card reaches a COV subscriber, with its Format-Type.

    python3 tests/credential_cov_test.py [--exe build/BACnetExampleBACCR] [--port 47812]

What a B-ACCR is for (135-2024 Annex L.7, cl. 12.36): a door controller subscribes to the
reader's Credential Data Input and each card read reaches it in a COV notification. A
client subscribes (SubscribeCOV, unconfirmed) to Credential Data Input 1, then:

    1. Supported_Formats lists simple-number32 (4), Supported_Format_Classes class 0.
    2. The initial notification carries Present_Value Format-Type UNDEFINED (0), empty:
       no card has been read yet (cl. 12.36.4).
    3. (keys) The up arrow presents a card: a notification carries Present_Value
       {simple-number32, class 0, the card's 4 octets}, and ReadProperty agrees.
    4. (keys) Two cards inside one second give two notifications, each with its own
       Update_Time (cl. 12.36.11: Update_Time changes on every read).
    5. (keys) While Out_Of_Service is TRUE a card does not change Present_Value
       (cl. 12.36.8) and sends no notification.

The keys reach the example on its stdin, which common/'s PollKey() reads on POSIX only
(Windows' _kbhit() reads a console, not a pipe), so on Windows steps 3-5 print SKIP.

Exit code 0 = every check passed.
"""
import os
import sys
import time
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import wiretest  # noqa: E402  (the vendored harness at the repository root)
from wiretest import codec, record, summary  # noqa: E402
from discovery_test import parser  # noqa: E402  (this example's options)

PRESENT_VALUE, OUT_OF_SERVICE, UPDATE_TIME = 85, 81, 189
SUPPORTED_FORMATS, SUPPORTED_FORMAT_CLASSES = 304, 305
OBJECT_TYPE_CREDENTIAL_DATA_INPUT = 37
CREDENTIAL = (OBJECT_TYPE_CREDENTIAL_DATA_INPUT, 1)
FORMAT_TYPE_UNDEFINED, FORMAT_TYPE_SIMPLE_NUMBER32 = 0, 4
PDU_UNCONFIRMED_REQUEST, SERVICE_UNCONFIRMED_COV_NOTIFICATION = 0x10, 0x02
SUBSCRIBER_PROCESS_IDENTIFIER = 11
FIRST_CARD = 0x00A1B2C3       # main.cpp's g_credentialValue; the up arrow presents the next one
ARROW_UP = "\x1b[A"
KEY_GAP = 0.1                 # seconds between two keys, so the example reads them one at a time


def context_values(octets):
    """{context tag number: value octets} of the primitive context tags at the top level of
    `octets` (a constructed value's contents)."""
    values, position, depth = {}, 0, 0
    while position < len(octets):
        number, is_context, kind, body, position = codec.read_tag(octets, position)
        depth += 1 if kind == "open" else -1 if kind == "close" else 0
        if kind == "value" and is_context and depth == 0:
            values[number] = body
    return values


def authentication_factor(octets):
    """(format type, format class, value octets) of a BACnetAuthenticationFactor, or None."""
    if octets is None:
        return None
    fields = context_values(octets)
    if 0 not in fields or 1 not in fields or 2 not in fields:
        return None
    return int.from_bytes(fields[0], "big"), int.from_bytes(fields[1], "big"), bytes(fields[2])


def card(number, format_type=FORMAT_TYPE_SIMPLE_NUMBER32):
    """The factor a presented card reads as: simple-number32, class 0, 4 octets."""
    return format_type, 0, number.to_bytes(4, "big")


def notification_values(payload):
    """{property identifier: value octets} from a COV notification's List_Of_Values ([4])."""
    values, position = {}, 2
    while position < len(payload):
        number, is_context, kind, _, position = codec.read_tag(payload, position)
        if is_context and number == 4 and kind == "open":
            break
    property_identifier = None
    while position < len(payload):
        number, is_context, kind, body, position = codec.read_tag(payload, position)
        if kind == "value" and number == 0:
            property_identifier = int.from_bytes(body, "big")
        elif kind == "open" and number == 2:
            start, depth = position, 1
            while depth:
                tag_start = position
                _, _, inner, _, position = codec.read_tag(payload, position)
                depth += 1 if inner == "open" else -1 if inner == "close" else 0
            values[property_identifier] = payload[start:tag_start]
        elif kind == "close" and number == 4:
            break
    return values


def is_notification(frame):
    return (frame.payload[:2] == bytes([PDU_UNCONFIRMED_REQUEST, SERVICE_UNCONFIRMED_COV_NOTIFICATION])
            and codec.context_object_id(2, *CREDENTIAL) in frame.payload)


def subscribe(client, port):
    return client.request(lambda invoke_id: bytes([0x00, 0x05, invoke_id, 0x05])
                          + codec.context_unsigned(0, SUBSCRIBER_PROCESS_IDENTIFIER)
                          + codec.context_object_id(1, *CREDENTIAL)
                          + bytes([0x29, 0x00])           # [2] Issue Confirmed Notifications = FALSE
                          + codec.context_unsigned(3, 120), port, timeout=2.0)


def notified(frame):
    """(Present_Value factor, Update_Time octets) a notification carries."""
    values = notification_values(frame.payload)
    return authentication_factor(values.get(PRESENT_VALUE)), values.get(UPDATE_TIME)


def present_cards(reader, client, count):
    """Press the up arrow `count` times and collect the notifications that follow (up to 3 s)."""
    client.frames.clear()
    for _ in range(count):
        reader.press(ARROW_UP)
        time.sleep(KEY_GAP)
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline and sum(map(is_notification, client.frames)) < count:
        client.collect(0.2)
    client.collect(0.5)               # and anything extra that follows
    return [frame for frame in client.frames if is_notification(frame)]


def main():
    args = parser().parse_args()
    reader = wiretest.start(args.exe, ["--port", args.port], "B-ACCR")
    client = wiretest.Client(retries=1)
    try:
        formats = client.read_property(args.port, *CREDENTIAL, SUPPORTED_FORMATS, timeout=2.0)
        format_entry = context_values(formats.value_octets or b"")
        classes = client.read_property(args.port, *CREDENTIAL, SUPPORTED_FORMAT_CLASSES, timeout=2.0)
        record("Supported_Formats lists simple-number32 (4), and Supported_Format_Classes class 0",
               formats.ok and format_entry.get(0) == bytes([FORMAT_TYPE_SIMPLE_NUMBER32]) and classes.value == 0,
               f"Supported_Formats {(formats.value_octets or b'').hex()}; Supported_Format_Classes {classes.describe()}")

        subscribed = subscribe(client, args.port)
        initial = client.wait_for(is_notification, 3.0)
        factor = notified(initial)[0] if initial else None
        record("SubscribeCOV is accepted; the initial notification's Present_Value is UNDEFINED, empty "
               "(no card read yet)", subscribed.ok and factor == (FORMAT_TYPE_UNDEFINED, 0, b""),
               f"{subscribed.describe()}; Present_Value {factor}")

        if os.name == "nt":
            print("[SKIP] presenting cards - the up arrow reaches the example through stdin on Linux/macOS only")
            return summary()

        found = present_cards(reader, client, 1)
        factor = notified(found[0])[0] if found else None
        read = client.read_property(args.port, *CREDENTIAL, PRESENT_VALUE, timeout=2.0)
        record("Up arrow (a card): a notification carries Present_Value {simple-number32, class 0, 00A1B2C4}, "
               "and ReadProperty agrees",
               factor == card(FIRST_CARD + 1) and authentication_factor(read.value_octets) == card(FIRST_CARD + 1),
               f"notification {factor}; read {authentication_factor(read.value_octets)}")

        found = present_cards(reader, client, 2)
        seen = [notified(frame) for frame in found]
        record("Two cards inside one second: two notifications, each with its card and its own Update_Time",
               len(seen) == 2 and [factor for factor, _ in seen] == [card(FIRST_CARD + 2), card(FIRST_CARD + 3)]
               and seen[0][1] is not None and seen[0][1] != seen[1][1],
               f"{[(factor, update_time.hex() if update_time else None) for factor, update_time in seen]}")

        client.frames.clear()
        client.write_property(args.port, *CREDENTIAL, OUT_OF_SERVICE, codec.application_boolean(True), timeout=2.0)
        client.wait_for(is_notification, 3.0)          # the Status_Flags change
        found = present_cards(reader, client, 1)
        read = client.read_property(args.port, *CREDENTIAL, PRESENT_VALUE, timeout=2.0)
        record("Out_Of_Service TRUE: a card sends no notification and Present_Value keeps the last card",
               not found and authentication_factor(read.value_octets) == card(FIRST_CARD + 3),
               f"{len(found)} notification(s); read {authentication_factor(read.value_octets)}")
        client.write_property(args.port, *CREDENTIAL, OUT_OF_SERVICE, codec.application_boolean(False), timeout=2.0)
    finally:
        client.close()
        reader.stop()
        if not all(wiretest.results.RESULTS):
            reader.keep_log()
    return summary()


if __name__ == "__main__":
    sys.exit(main())
