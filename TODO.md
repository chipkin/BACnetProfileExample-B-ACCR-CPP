# TODO - known gaps

At v1.1.1, CAS BACnet Stack `6.x` @ `1e7dffe2b` (6.0.23). Re-check every entry
whenever the stack version changes.

**This is a Blocked Example.** What a B-ACCR is for, reporting the credential
presented at a door (ANSI/ASHRAE 135-2024 Annex L.7), needs item 1. It is a
part of the stack that is not on its public API yet; contact Chipkin if you
need B-ACCR. The README's Blocked Example note describes what the example does
today.

## 1. A presented credential cannot be reported

Tracked by the stack team as stack #3934, closed in stack 6.2.0: the stack can
now hold a Credential Data Input itself (`BACnetStack_AddCredentialDataInputObject`,
`BACnetStack_SetCredentialDataInputSupportedFormats`,
`BACnetStack_SetCredentialDataInputSupportedFormatClasses`,
`BACnetStack_PushCredentialDataInputFactor`), reporting each factor's format and
sending a COV notification for every read. This example does not use that API
yet, so everything below still describes it.

- **What:** the stack wraps the application's OctetString callback for
  Credential Data Input `Present_Value` as `BACnetAuthenticationFactor(0, 0,
  ...)`, so every read reports Format-Type `0` (`UNDEFINED`), which clause
  12.36.4 reserves for "no current authentication factor". The public API has
  a callback for `Supported_Formats` (`RegisterCallbackGetPropertyAuthenticationFactorFormat`),
  but none that carries the Format-Type of `Present_Value`.
- **Also:** `Update_Time` has whole-second resolution, so two presentations
  within one second send one COV notification, not two.
- **Also:** while Credential Data Input 1 is out of service, its
  `Present_Value` should be writable (Table 12-43 footnote 1), but a write is
  refused write-access-denied: no Set callback on the public API carries a
  `BACnetAuthenticationFactor`. `tests/out_of_service_test.py` reports it as a
  `[KNOWN GAP]`.
- **When it is fixed:** report the card as `simple-number32`, add Wire Tests
  that prove a presented credential reaches a subscribing client, and remove
  the Blocked Example note.
