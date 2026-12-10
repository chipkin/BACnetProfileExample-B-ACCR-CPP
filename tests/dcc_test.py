#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""B-ACCR Wire Test: DeviceCommunicationControl, with a password (DM-DCC-B).

    python3 tests/dcc_test.py [--exe build/BACnetExampleBACCR] [--port 47812]

B-ACCR requires DM-DCC-B (135-2024 Annex L.7). The test starts the reader with
--dcc-password olive (the default is "", no password required). Cl. 16.1.2: with DISABLE_INITIATION "the responding BACnet-user shall
discontinue the initiation of messages" until a valid DCC ENABLE; and "If the 'Password'
parameter is invalid or absent when a password is required ... an Error-PDU with 'Error
Class' = SECURITY and 'Error Code' = PASSWORD_FAILURE shall be issued." A client
subscribes to Analog Input 1 (SubscribeCOV, unconfirmed); a COV notification is the
message the credential reader initiates.

    1. When it fails: DCC DISABLE_INITIATION with a wrong password, and with none ->
       SECURITY / PASSWORD_FAILURE each time. Control: the reader still initiates - an
       Out_Of_Service write is followed by a COV notification.
    2. DCC DISABLE_INITIATION with the right password -> SimpleACK. The reader still
       answers (the write is SimpleACKed) but sends no COV notification.
    3. DCC ENABLE with the right password -> SimpleACK; the next write notifies again.

Exit code 0 = every check passed.
"""
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import wiretest  # noqa: E402  (the vendored harness at the repository root)
from wiretest import alarm, codec, record, summary  # noqa: E402
from discovery_test import parser  # noqa: E402  (this example's options)
from out_of_service_cov_test import (OUT_OF_SERVICE, SUBSCRIBER_PROCESS_IDENTIFIER,  # noqa: E402
                                     is_notification, subscribe_cov)

PASSWORD = "olive"                # passed to the reader as --dcc-password
SECURITY_PASSWORD_FAILURE = (alarm.ERROR_CLASS_SECURITY, alarm.ERROR_CODE_PASSWORD_FAILURE)
ANALOG_INPUT = wiretest.OBJECT_TYPE_ANALOG_INPUT
QUIET_WAIT = 3.0                  # seconds without a notification that count as "none sent"


def dcc(client, port, enable_disable, password):
    return client.request(lambda invoke_id: alarm.device_communication_control_request(
        invoke_id, enable_disable, password), port, timeout=2.0)


def write_out_of_service(client, port, value):
    """WriteProperty Analog Input 1 Out_Of_Service; return the answer and the notification (or None)."""
    client.frames.clear()
    answer = client.write_property(port, ANALOG_INPUT, 1, OUT_OF_SERVICE, codec.application_boolean(value),
                                   timeout=2.0)
    return answer, client.wait_for(is_notification(ANALOG_INPUT, 1), QUIET_WAIT)


def run(client, port):
    subscribed = client.request(subscribe_cov(ANALOG_INPUT, 1, 300), port, timeout=2.0)
    initial = client.wait_for(is_notification(ANALOG_INPUT, 1), 3.0)
    record("SubscribeCOV to Analog Input 1 is accepted and the initial notification arrives",
           subscribed.ok and initial is not None, f"{subscribed.describe()}; initial {'seen' if initial else 'none'}")

    # --- 1. When it fails: the wrong password ---------------------------------------------
    answer = dcc(client, port, alarm.DCC_DISABLE_INITIATION, "wrong")
    record("When it fails: DCC disable-initiation, wrong password -> SECURITY / PASSWORD_FAILURE",
           answer.error == SECURITY_PASSWORD_FAILURE, answer.describe())
    answer = dcc(client, port, alarm.DCC_DISABLE_INITIATION, None)
    record("When it fails: DCC disable-initiation, no password -> SECURITY / PASSWORD_FAILURE",
           answer.error == SECURITY_PASSWORD_FAILURE, answer.describe())
    answer, notification = write_out_of_service(client, port, True)
    record("Control: the refused DCC changed nothing - Out_Of_Service TRUE is followed by a notification",
           answer.ok and notification is not None,
           f"{answer.describe()}; notification {'seen' if notification else f'not seen in {QUIET_WAIT} s'}")

    # --- 2. Disable initiation ----------------------------------------------------------------
    answer = dcc(client, port, alarm.DCC_DISABLE_INITIATION, PASSWORD)
    record("DCC disable-initiation with the right password -> SimpleACK", answer.ok, answer.describe())
    answer, notification = write_out_of_service(client, port, False)
    record("While disabled the reader still answers (Out_Of_Service FALSE SimpleACKed) but sends no notification",
           answer.ok and notification is None,
           f"{answer.describe()}; notification {'seen' if notification else f'none in {QUIET_WAIT} s'}")

    # --- 3. Enable --------------------------------------------------------------------------
    answer = dcc(client, port, alarm.DCC_ENABLE, PASSWORD)
    record("DCC enable with the right password -> SimpleACK", answer.ok, answer.describe())
    answer, notification = write_out_of_service(client, port, True)
    record("Enabled again: Out_Of_Service TRUE is followed by a notification",
           answer.ok and notification is not None,
           f"{answer.describe()}; notification {'seen' if notification else f'not seen in {QUIET_WAIT} s'}")
    write_out_of_service(client, port, False)

    # Cancel the subscription (SubscribeCOV with neither Issue Confirmed Notifications nor Lifetime).
    client.request(lambda invoke_id: bytes([0x00, 0x05, invoke_id, 0x05])
                   + codec.context_unsigned(0, SUBSCRIBER_PROCESS_IDENTIFIER)
                   + codec.context_object_id(1, ANALOG_INPUT, 1), port, timeout=2.0)


def main():
    args = parser().parse_args()
    reader = wiretest.start(args.exe, ["--port", args.port, "--dcc-password", PASSWORD], "B-ACCR")
    client = wiretest.Client(retries=1)
    try:
        run(client, args.port)
    finally:
        client.close()
        reader.stop()
    return summary()


if __name__ == "__main__":
    sys.exit(main())
