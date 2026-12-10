# TODO - known gaps

At v1.2.0, CAS BACnet Stack `6.x` @ `343774c8d` (6.3.0). Re-check every entry
whenever the stack version changes.

No open entries.

## 1. A presented credential could not be reported - resolved

Tracked by the stack team as stack #3934, closed in stack 6.2.0. Until then the
stack served Credential Data Input `Present_Value` from the application's
OctetString callback with Format-Type `0` (`UNDEFINED`, "no credential"),
`Update_Time` at whole-second resolution, and refused a `Present_Value` write
while the object was out of service. This made B-ACCR a Blocked Example.

The example now lets the stack hold the object
(`BACnetStack_AddCredentialDataInputObject`, with
`BACnetStack_SetCredentialDataInputSupportedFormats` and
`BACnetStack_SetCredentialDataInputSupportedFormatClasses`) and reports each
card with `BACnetStack_PushCredentialDataInputFactor`, as `simple-number32`.
`tests/credential_cov_test.py` shows a card reaching a COV subscriber with its
Format-Type, two cards in one second giving two notifications, and
`tests/out_of_service_test.py` writes `Present_Value` while out of service.
