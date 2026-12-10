# B-ACCR Wire Tests

Tests that drive the running example over BACnet/IP from outside it, the way a
client sees the device: every property every object lists must read as a value;
a card presented at the reader reaches a COV subscriber with its Format-Type;
the out-of-service writes and their COV notifications; and
DeviceCommunicationControl. They are
written against the series' shared harness in
[`../wiretest/`](../wiretest/README.md) (vendored, like `common/`); everything
specific to this example is here. Python 3 standard library only - nothing to
`pip install`.

## Running

Build the example (README "Build"), then from the repository root:

```bash
python3 tests/run_wire_tests.py --exe build/BACnetExampleBACCR
```

On Windows, `--exe build\Release\BACnetExampleBACCR.exe`. It ends with
`ALL WIRE TESTS PASSED` (exit 0) or the scripts that failed. `--port` (default
47812) is the UDP port the test starts the device on. It takes a few seconds.
CI (`.github/workflows/release.yml`) runs it on Linux after the smoke test.

## The setup

```
test client (127.0.0.1, ephemeral UDP port)  - the client
    |  BACnet/IP, unicast
BACnetExampleBACCR  UDP --port               - Device 389012
```

The client is a Python BACnet client (`wiretest.Client`), never another example's
binary. It plays a BACnet client such as Chipkin BACnet Explorer.

## `discovery_test.py` - every listed property reads as a value

The same discovery test every example in the series has; only the device
instance, executable name, port and the expected objects differ.

1. **Who-Is** (for 389012, unicast) -> the device's I-Am. Who-Is is
   unconfirmed, so if no I-Am comes back in 3 s it is sent once more, with a
   visible `[RETRY]` line.
2. **Device `Object_List`** names exactly the Device, Analog Input 1, Binary
   Input 1, Multi-state Input 1, Credential Data Input 1 and Network Port 1.
   This is the control: a walk over nothing would pass.
3. For each object, **`Property_List`** reads, and a ReadProperty of every
   property it lists - plus `Object_Identifier`, `Object_Name`, `Object_Type`
   and `Property_List`, which cl. 12.1.1.4.1 leaves out of the list - returns a
   ComplexACK. An Error, Reject, Abort or no answer prints an `[UNREADABLE]` line
   and fails the check. 135-2024 cl. 12.1.1.4.1: Property_List holds "one
   property identifier for each property that exists within the object".
4. Network Port 1's **`IP_DNS_Server` (406)**, **`FD_BBMD_Address` (418)** and
   **`FD_Subscription_Lifetime` (419)** are each listed and read as a value.
5. Device **`Database_Revision`** reads 6: the stack adds one per object added at
   start-up (cl. 12.11), and it still reads 6 after Credential Data Input 1's
   `Out_Of_Service` is written TRUE and back to FALSE - a value change, not an
   object database change.
6. Analog Input 1's **`COV_Increment`** is listed in its `Property_List` and
   reads 1.0: the object supports COV reporting, so cl. 12.2.16 requires it.

It does not check what the Credential Data Input's `Present_Value` holds;
`credential_cov_test.py` does.

## `configuration_test.py` - the Device's identity is configurable at start-up

BACnet requires the Device's Object_Identifier and Object_Name to be
configurable (135-2024 cl. 12.1.1.3, 12.1.1.4); Object_Name must be unique
across the internetwork, so two units cannot share a compile-time name. The
credential reader is started several ways, and its help is checked:

1. **No options (control):** Device 389012 answers Who-Is, and its
   `Object_Name` is the default `Chipkin Example B-ACCR`.
2. **`--deviceID 389912 --deviceName "Chipkin Example B-ACCR Unit 2"`:** the
   device answers Who-Is as 389912, its `Object_Name` reads the configured
   name, Device 389012 is gone (Error OBJECT / UNKNOWN_OBJECT), the ready line
   names the configured device, and a Who-Has by that name gets an I-Have
   from Device 389912 with that name (DM-DOB-B).
3. **Boundaries:** an empty name and a 256-byte name each print a warning and
   keep the default; a 255-byte name (the limit) reads back whole.
4. **The command line:** `--help` lists `--port`, `--deviceID`, `--deviceName`,
   `--dcc-password` and `--xml`; with `--xml` the console shows each frame as
   an XML block.

## `out_of_service_test.py` - Present_Value is writable while out of service

135-2024 cl. 12.2.4 and footnote 1 of Tables 12-2, 12-5, 12-19 and 12-43: an
input's `Present_Value` (and a Credential Data Input's `Reliability`) "is
required to be writable when Out_Of_Service is TRUE". For Analog Input 1,
Binary Input 1, Multi-state Input 1 (`Present_Value`) and Credential Data
Input 1 (`Reliability`):

1. **In service**, a write is refused (Error PROPERTY / WRITE_ACCESS_DENIED).
2. **`Out_Of_Service` TRUE**, the write is accepted and reads back; a
   Multi-state value above `Number_Of_States` is refused VALUE_OUT_OF_RANGE.
3. **`Out_Of_Service` FALSE**, the property reads the input's own value again.

Credential Data Input 1's `Present_Value` is checked too: in service a write
of a `BACnetAuthenticationFactor` is refused WRITE_ACCESS_DENIED; out of
service `{simple-number32, class 0, 00A1B2C4}` is accepted and reads back with
that Format-Type. The stack holds this object and takes the write itself.

## `out_of_service_cov_test.py` - an Out_Of_Service change notifies COV subscribers

135-2024 cl. 13.1 / Table 13-1: a COV notification is sent when `Status_Flags`
changes at all, and writing `Out_Of_Service` flips its OUT_OF_SERVICE bit. A
client subscribes (SubscribeCOV, unconfirmed) to Analog Input 1 and to Credential
Data Input 1, sees the initial notification, then writes `Out_Of_Service`
TRUE, (Analog Input 1) `Present_Value` 30.0, and `Out_Of_Service` FALSE: each
write must be answered with a SimpleACK and then followed by a notification for
the object within 3 s (the notification reports the write's effect, so it comes
after the answer).

## `credential_cov_test.py` - a presented card reaches a COV subscriber

What a B-ACCR is for (135-2024 Annex L.7, cl. 12.36): a door controller
subscribes to the reader's Credential Data Input, and each card read reaches it
in a COV notification. A client subscribes (SubscribeCOV, unconfirmed) to
Credential Data Input 1, then:

1. **`Supported_Formats`** lists `simple-number32` (4), and
   **`Supported_Format_Classes`** class 0.
2. **The initial notification** carries `Present_Value` Format-Type
   `UNDEFINED` (0) with an empty value: no card has been read yet
   (cl. 12.36.4).
3. **The up arrow presents a card:** a notification carries `Present_Value`
   `{simple-number32, class 0, 00A1B2C4}`, and a ReadProperty agrees.
4. **Two cards inside one second** give two notifications, each with its card
   and its own `Update_Time` (cl. 12.36.11).
5. **While `Out_Of_Service` is TRUE**, a card sends no notification and
   `Present_Value` keeps the last card (cl. 12.36.8).

Steps 3-5 type the up arrow on the example's stdin, which common/'s `PollKey()`
reads on Linux/macOS only (Windows' `_kbhit()` reads a console, not a pipe), so
on Windows they print `[SKIP]` and the script runs steps 1-2.

## `dcc_test.py` - DeviceCommunicationControl, with a password

B-ACCR requires DM-DCC-B. 135-2024 cl. 16.1.2: with DISABLE_INITIATION the
device stops initiating messages until a valid ENABLE, and a wrong or missing
password is answered with an Error SECURITY / PASSWORD_FAILURE. The test starts
the device with `--dcc-password olive`. A client subscribes (SubscribeCOV,
unconfirmed) to Analog Input 1, because a COV notification is the message this
device initiates, then:

1. **When it fails:** DCC `disable-initiation` with a wrong password, and with
   none, is answered SECURITY / PASSWORD_FAILURE each time. **Control:** an
   `Out_Of_Service` write is still followed by a notification.
2. **`disable-initiation` with the right password** is SimpleACKed. The next
   `Out_Of_Service` write is still SimpleACKed (the device keeps answering), but
   no notification follows within 3 s.
3. **`enable` with the right password** is SimpleACKed, and the next write is
   followed by a notification again.

## Results

Run 2026-10-15, stack `6.x` @ `64b2cfac5` (6.0.23), `wiretest/` 0.6.0,
`common/` 3.4.0:

| Platform | Build | Result |
|---|---|---|
| Windows | STATIC (msbuild `ReleaseLib|x64` stack lib, VS 18 NMake) | 12/12 - PASS, 89 reads, no `[RETRY]` |
| Linux (WSL Ubuntu 22.04) | STATIC (`projects/linux` makefile stack lib) | 12/12 - PASS, 89 reads, no `[RETRY]` |
| Windows, re-run 2026-10-26 at `6.x` @ `69b6249f`, `common/` 3.5.0 | CMake SOURCE, VS 18 | discovery 12/12 (88 reads), configuration 18/18 - PASS, no `[RETRY]` |
| Windows, run 2026-12-04 at `6.x` @ `83e04a2d` (6.1.2), `common/` 3.6.1 | CMake SOURCE, VS 18 | discovery 15/15, configuration 18/18, out of service 13/13 (1 known gap), out-of-service COV 7/7, DCC 8/8 - PASS |
| Windows, run 2026-12-10 at `6.x` @ `343774c8d` (6.3.0), `common/` 3.7.0 | CMake SOURCE, VS 18 | discovery 15/15, configuration 18/18, out of service 15/15, out-of-service COV 7/7, credential COV 2/2 (keys part SKIP), DCC 8/8 - PASS |
| Linux (WSL Ubuntu), same day and commit | CMake SOURCE, GCC | discovery 15/15, configuration 18/18, out of service 15/15, out-of-service COV 7/7, credential COV 5/5, DCC 8/8 - PASS |
