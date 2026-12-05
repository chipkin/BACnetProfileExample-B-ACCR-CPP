# BACnet B-ACCR (Access Control Credential Reader) - C++ example

> **Blocked Example.** The CAS BACnet Stack cannot yet do what a B-ACCR is for -
> reporting the credential presented at a door, and pushing that report to
> subscribers (ANSI/ASHRAE 135-2024 Annex L.7). One part of the stack is
> missing from its public API: a way to report a credential's Format-Type
> (stack #3934). Chipkin has not yet added it to the public API; contact
> Chipkin if you need B-ACCR. What that means today:
>
> - **Every read of Credential Data Input 1's `Present_Value` says "no
>   credential".** The stack wraps the application's OctetString callback as a
>   `BACnetAuthenticationFactor` with Format-Type `0` and Format-Class `0`.
>   Format-Type `0` is `UNDEFINED`, which clause 12.36.4 reserves for "there is
>   no current authentication factor value read by this object". The card bytes
>   ride along, but a conforming client must ignore them. The public API has
>   no way to report the real Format-Type (`simple-number32`, the one format
>   this reader lists in `Supported_Formats`).
> - **Two card presentations in the same second produce one COV
>   notification, not two.** COV on a Credential Data Input is triggered by
>   `Update_Time`, and this example serves `Update_Time` from `time()`, which
>   has whole-second resolution (hundredths are always `0`). A second
>   presentation inside the same second does not change `Update_Time`. (Read
>   from the code, not yet shown by a Wire Test.)
> - **While Credential Data Input 1 is out of service, its `Present_Value`
>   cannot be written.** Table 12-43 footnote 1 requires it to be writable then,
>   but the public API has no Set callback that carries a
>   `BACnetAuthenticationFactor`, so the write is refused
>   `write-access-denied`. The Wire Test `out_of_service_test.py` reports it as
>   a `[KNOWN GAP]`. (Its `Reliability` is writable while out of service.)
>
> What it does today: a discoverable BACnet/IP device with the three sensor
> objects, the Credential Data Input and the Network Port; ReadProperty;
> WriteProperty of `Out_Of_Service`, and of the out-of-service values;
> SubscribeCOV on Analog Input 1 and on the Credential Data Input; and
> DeviceCommunicationControl. It reports **no** usable credential.

A tutorial example showing how to implement as much of the BACnet **B-ACCR
(Access Control Credential Reader)** device profile as the
[CAS BACnet Stack](https://store.chipkin.com/services/stacks/bacnet-stack)
supports today, in C++. It listens on **BACnet/IP (UDP 47808)**, answers
**ReadProperty** and **WriteProperty** requests, is discoverable via
**Who-Is / I-Am**, pushes its credential and sensor readings to subscribers
with **SubscribeCOV** instead of making every client poll, and obeys
**DeviceCommunicationControl**.

**[Download a prebuilt binary](https://github.com/chipkin/BACnetProfileExample-B-ACCR-CPP/releases)**
(Windows and Linux x64) - or build it yourself, see [Build](#build) below.

- **[TUTORIAL.md](TUTORIAL.md)** - how to extend this example (including how
  to make a property COV-subscribable) and how to review it for conformance.
  Read it when you start turning this into your own device.
- **[docs/PICS.md](docs/PICS.md)** - the Protocol Implementation Conformance
  Statement: every object, every property, and who answers it.

> **Versions:** this document describes **example v1.1.1**, built and verified
> against **CAS BACnet Stack 6.0.23** (`6.x` @ `1e7dffe2b`), at
> **Protocol_Revision 30**, with the vendored `common/` helper at **v3.7.0**.
> Running the example prints all three - if what it prints disagrees with this
> line, trust the program and check `CHANGELOG.md`.

## What is the B-ACCR (Access Control Credential Reader) profile?

**B-ACCR (Access Control Credential Reader)**, defined in Annex L.7
(Miscellaneous) of ANSI/ASHRAE 135, is a device - typically a card/badge
reader at a door - that reports the credential most recently presented, and
**pushes** that report to subscribers rather than requiring them to poll. Its
one distinguishing object is **Credential Data Input**.

A B-ACCR answers **ReadProperty** and **WriteProperty**, executes
**SubscribeCOV** (and sends COV notifications) and
**DeviceCommunicationControl**, and is discoverable. It does not require
**ReadPropertyMultiple / WritePropertyMultiple**, **alarming / event
reporting**, **scheduling**, or **trending**, and this example implements none
of them on purpose.

**But it is still a full BACnet device.** Even this profile must present the
standard object model - a **Device** object, a **Network Port** object (every
device needs one), and its objects - and each object must expose all of its
**required properties**. The CAS BACnet Stack generates most of those
automatically (Object_Identifier, Object_Type, Status_Flags, Object_List,
Protocol_*, ...); this example supplies the handful that are
application-specific. The result is conformant for **Protocol_Revision 30**.
[docs/PICS.md](docs/PICS.md) lists every property and who answers it.

More: [the B-ACCR profile](https://bacnetstack.com/documentation/profiles/b-accr/) on
bacnetstack.com, and [all the profiles](https://bacnetstack.com/profiles/).

## The device this example creates

```
Device 389012  "Chipkin Example B-ACCR"   (Vendor 389 - Chipkin Automation Systems)
    │
    ├── Analog Input  1            "Bronze"    Present_Value  21.5    (REAL, degrees Celsius; read-only; COV-subscribable)
    ├── Binary Input  1            "Emerald"   Present_Value  inactive  (0 = inactive / 1 = active; read-only)
    ├── Multi-State Input 1        "Hot Pink"  Present_Value  1       (state, 1..3; read-only)
    ├── Credential Data Input 1    "Flax"      Present_Value  (card 0x00A1B2C3)  (AuthenticationFactor; read-only; Update_Time COV-subscribable)
    └── Network Port 1             "Vermilion" the BACnet/IP port    (required on every device)
```

`Out_Of_Service` is writable (DS-WP-B) on the four input objects (Bronze,
Emerald, Hot Pink, Flax). While it is TRUE, the object's substitute value is
writable too, as BACnet requires: `Present_Value` on Bronze, Emerald and Hot
Pink, and `Reliability` on Flax (Flax's `Present_Value` cannot be written; see
the Blocked Example note). **Credential Data Input 1 (Flax)** is the B-ACCR
addition - the object that makes this a credential reader.

## The scenario: a door controller watches the reader for a presented card

A door controller (any BACnet client, or the Python client in
[`tests/`](tests/README.md)) finds the reader and subscribes to it, so that
each card presented at the door reaches it without polling:

1. **It discovers the reader (DM-DDB-B, DM-DOB-B)** with Who-Is, and reads its
   `Object_List`.
2. **It subscribes (DS-COV-B, DS-ACCDI-B).** SubscribeCOV on Credential Data
   Input 1 "Flax" (the stack monitors its `Update_Time`): the initial
   notification carries `Present_Value` and `Update_Time`. Each card
   presented sends another notification. Today the `Present_Value` it carries
   says "no credential" (the Blocked Example note).
3. **A technician takes an input out of service (DS-WP-B)** with a
   WriteProperty of `Out_Of_Service`, and writes a substitute value; every COV
   subscriber is told, because the OUT_OF_SERVICE bit of `Status_Flags`
   changed.
4. **A management station quiets the reader (DM-DCC-B).**
   DeviceCommunicationControl `disable-initiation`, with the password, stops
   the reader sending COV notifications; it still answers requests. `enable`
   turns them back on.

**When it fails**, the client gets an Error: a write to `Present_Value` while
the object is in service answers `write-access-denied`; a Multi-State value
outside 1..3 answers `value-out-of-range`; a DeviceCommunicationControl with a
wrong or missing password answers SECURITY / `password-failure`.

### What is simulated

None of the simulation is BACnet code:

- **The sensor values.** Analog Input 1 "Bronze" is moved by the up/down arrow
  keys; the other inputs are constants.
- **The card presentation.** The same up/down keys simulate a new card at
  Credential Data Input 1 "Flax": the card number goes up or down by one and
  `Update_Time` becomes the current time. A real reader would do this from its
  reader hardware.

### Communication control (DM-DCC-B)

DeviceCommunicationControl is password-checked: the callback in `main.cpp`
compares the request's password with the one set at start-up
(`CASExampleHelper::PasswordMatches()`), set with `--dcc-password` (none by
default: any request is accepted). The stack runs the
enable/disable state machine and the optional re-enable timer. At
Protocol_Revision 30 the stack refuses the deprecated plain `disable` with
`service-request-denied`; use `disable-initiation`.

More: [DeviceCommunicationControl](https://bacnetstack.com/documentation/using-the-stack/device-communication-control/)
on bacnetstack.com.

## What this example supports

The example implements as much of the B-ACCR profile as the CAS BACnet Stack's
public API supports today - and nothing more, which is the point of a profile
example. Because this profile's BIBBs are a superset of the **B-GENERAL**
baseline, a conformant device necessarily satisfies **B-GENERAL** too - that is
subsumption, not a second claim.

### BIBBs (BACnet Interoperability Building Blocks)

These seven are what the B-ACCR profile requires.

| BIBB | Description | Supported |
|------|-------------|:---------:|
| [DS-RP-B](https://bacnetstack.com/documentation/bibbs/ds-rp-b/) | Data Sharing - ReadProperty - B | ✅ |
| [DS-WP-B](https://bacnetstack.com/documentation/bibbs/ds-wp-b/) | Data Sharing - WriteProperty - B | ✅ |
| [DS-COV-B](https://bacnetstack.com/documentation/bibbs/ds-cov-b/) | Data Sharing - COV - B | ✅ |
| [DS-ACCDI-B](https://bacnetstack.com/documentation/bibbs/ds-accdi-b/) | Data Sharing - Access Credential Data Input - B | ✅ (the credential reads as "no credential": stack #3934) |
| [DM-DDB-B](https://bacnetstack.com/documentation/bibbs/dm-ddb-b/) | Device Management - Dynamic Device Binding - B | ✅ |
| [DM-DOB-B](https://bacnetstack.com/documentation/bibbs/dm-dob-b/) | Device Management - Dynamic Object Binding - B | ✅ |
| [DM-DCC-B](https://bacnetstack.com/documentation/bibbs/dm-dcc-b/) | Device Management - DeviceCommunicationControl - B | ✅ |

### Services (executed / B-side)

| Service | Notes |
|---------|-------|
| ReadProperty | Responds to property reads (DS-RP-B). |
| WriteProperty | `Out_Of_Service` on the four input objects (DS-WP-B). While an object is out of service, also its substitute value: `Present_Value` on Analog, Binary and Multi-State Input 1, `Reliability` on Credential Data Input 1. Anything else is refused. |
| SubscribeCOV | Confirmed and unconfirmed subscriptions to Analog Input 1's `Present_Value` (its `COV_Increment` is 1.0) and Credential Data Input 1's `Update_Time` (DS-COV-B); both notifications carry `Present_Value`. See [TUTORIAL.md](TUTORIAL.md#add-cov-to-a-new-property) for why the subscribed property differs per object type. |
| DeviceCommunicationControl | `enable` and `disable-initiation`, with the `--dcc-password` password if one is set (DM-DCC-B). |
| Who-Is / I-Am | Answers Who-Is with I-Am, and broadcasts an I-Am on start-up (DM-DDB-B). |
| Who-Has / I-Have | Answers Who-Has with I-Have (DM-DOB-B). |

### Object types

| Object type | Instance | Name | Access |
|-------------|:--------:|------|--------|
| Device | 389012 | Chipkin Example B-ACCR | - |
| Analog Input | 1 | Bronze | read-only; `Present_Value` COV-subscribable |
| Binary Input | 1 | Emerald | read-only |
| Multi-State Input | 1 | Hot Pink | read-only |
| Credential Data Input | 1 | Flax | read-only; `Update_Time` COV-subscribable (notification carries `Present_Value`) |
| Network Port | 1 | Vermilion | - |

"read-only" means in service: while `Out_Of_Service` is TRUE the substitute
value is writable, as described above. Every required property of every
object, and who answers it, is in [docs/PICS.md](docs/PICS.md).

## Requires the CAS BACnet Stack (licensed product)

This example **builds against the CAS BACnet Stack, which is a commercial Chipkin
product** - it is not free or open source, and there is no public/trial build.
The stack is referenced here as the **private** git submodule
`submodules/cas-bacnet-stack`; you can only fetch and build it once you have a CAS
BACnet Stack license and access to that repository.

**To get the CAS BACnet Stack (and access to build this example), contact
Chipkin:** <https://store.chipkin.com/services/stacks/bacnet-stack> or
sales@chipkin.com.

You do not need a stack licence to *read* this example, or to run a
[prebuilt release binary](https://github.com/chipkin/BACnetProfileExample-B-ACCR-CPP/releases).
The licence is what lets you *build* it - that is the part the stack submodule
gates.

## What's in this repository

This is a **self-contained** project. It ships:

- `main.cpp` - the example device.
- `common/` - the shared helper (UDP, callbacks, CLI, keyboard) vendored in.
- `CMakeLists.txt` - the build, the same on Windows, Linux, and macOS.
- `docs/PICS.md` - the conformance statement.
- `docs/objects.json` - source for `docs/PICS.md`'s generated object tables.
- `TODO.md` - what B-ACCR requires that this example does not yet do, and why.
- `tests/` - the [Wire Tests](#wire-tests), and `wiretest/`, the shared Python
  harness they are written against (vendored, like `common/`).
- `submodules/cas-bacnet-stack/` - the **CAS BACnet Stack as a git submodule**
  (private; requires a license - see above). Its sources are compiled into the
  executable, so there is no library or DLL to build, ship, or install.

## Prerequisites

- A C++17 compiler (MSVC, GCC, or Clang).
- CMake >= 3.15.
- Git (to fetch the stack submodule).

### Windows

- **C++ compiler** - install
  [Visual Studio Community](https://visualstudio.microsoft.com/downloads/)
  (free) and select the **"Desktop development with C++"** workload.
- **CMake** - from <https://cmake.org/download/>, or `winget install Kitware.CMake`.

### Linux / macOS

- Debian/Ubuntu: `sudo apt install build-essential cmake git`
- macOS: `xcode-select --install` and `brew install cmake`

## Build

CMake only, and the same two commands on every platform:

```bash
git clone --recursive https://github.com/chipkin/BACnetProfileExample-B-ACCR-CPP.git
cd BACnetProfileExample-B-ACCR-CPP

cmake -B build -S .
cmake --build build --config Release
```

Already cloned without `--recursive`? Run `git submodule update --init --recursive`
first - the build needs the stack submodule.

> **The first build takes a few minutes** - it compiles the entire CAS BACnet
> Stack (~600 source files) into the executable. Rebuilds after that are
> incremental and take seconds.

If your CAS BACnet Stack lives somewhere other than the bundled submodule, point
CMake at it: `cmake -B build -S . -D CAS_STACK_DIR=/path/to/cas-bacnet-stack`.

More: [Building the examples](https://bacnetstack.com/documentation/getting-started/building-the-examples/)
and [stack presets](https://bacnetstack.com/documentation/configuration/presets/)
on bacnetstack.com. This example builds with the stack's default options. For a
smaller build, the `STACK_OPTION_PROFILE_B_ACCR` preset turns on the services
B-ACCR requires (SubscribeCOV and DeviceCommunicationControl beside the core
services) and the Credential Data Input object type; choose the example's other
object types (Analog, Binary and Multi-State Input, Network Port) yourself.

## Run

```bash
# Linux / macOS
./build/BACnetExampleBACCR

# Windows
.\build\Release\BACnetExampleBACCR.exe
```

Expected output:

```
BACnet B-ACCR (Access Control Credential Reader) Example - C++ v1.1.1
CAS BACnet Stack version: 6.0.23.0
Common helper (common/) version: 3.7.0
FYI: Listening for BACnet/IP on UDP port 47808 (Network Port 1).
TX 21 bytes to 192.168.3.255:47808 (broadcast) (Network Port 1) - Unconfirmed: I-Am
FYI: Device 389012 ("Chipkin Example B-ACCR") ready. Vendor ID 389. Press 'h' for help.
```

The `TX` line is the start-up I-Am the device broadcasts to announce itself. It
goes to the **local subnet broadcast** address (here `192.168.3.255`, computed
from the Network Port's interface), not the global `255.255.255.255`. As clients
talk to the device you'll see `RX ... bytes from ...` and `TX ... bytes to ...`
lines showing the traffic; a WriteProperty prints a line such as
`WriteProperty: Analog Input 1 (Bronze) Out_Of_Service <- true`, a
DeviceCommunicationControl a line such as
`DeviceCommunicationControl: disable-initiation (keep responding) (indefinitely)`,
and a SubscribeCOV-driven notification is visible as outbound traffic to the
subscriber's address.

The device listens on UDP **47808** (BACnet/IP). Allow that port through your
firewall. To use a different port, pass `--port` (see below).

> **A wall of red `Error:` lines at start-up is expected and is not your bug** -
> it is the stack's own debug logging (the device hearing its own broadcast I-Am,
> and a one-time BACnet/SC UUID notice). [TUTORIAL.md](TUTORIAL.md#troubleshooting)
> explains both. More: [Troubleshooting](https://bacnetstack.com/documentation/getting-started/troubleshooting/)
> and [debug logging](https://bacnetstack.com/documentation/using-the-stack/debug-logging/)
> on bacnetstack.com.

### Command-line options

| Option | Default | Meaning |
|--------|---------|---------|
| `--port <n>` | `47808` | UDP port to listen on (BACnet/IP). |
| `--deviceID <n>` | `389012` | The device's BACnet instance number (BACnet requires this to be configurable). |
| `--deviceName <text>` | `Chipkin Example B-ACCR` | The Device object's `Object_Name`, 1..255 bytes, no control characters. It must be unique across the BACnet internetwork, so give every unit its own (BACnet requires it to be configurable, like the instance). An invalid value prints a warning and keeps the default. |
| `--dcc-password <string>` | `""` (none) | The password DeviceCommunicationControl requires. Empty accepts any request. Prints a `FYI: ... requires a password` line at start-up (never the password). It crosses the wire in plaintext: a guard against accidents, not security. |
| `--xml` | off | Print every received and sent BACnet message as an indented XML block instead of a one-line summary (very verbose; for protocol debugging). |
| `--help`, `-h` | - | Show usage and exit. |
| `--version` | - | Print the example, stack, and `common/` helper versions, then exit. |

### Interactive commands

While the example runs, these keys are available:

| Key | Action |
|-----|--------|
| `h` | Show the version information and this command list. |
| `q` | Quit. |
| up arrow | Increase Analog Input 1 (`Bronze`) by 1.1, **and** simulate a new card presented at Credential Data Input 1 (`Flax`) - both fire a COV notification to any subscriber. |
| down arrow | The same, decreasing. |

## Verify

Use a BACnet client such as the
[**CAS BACnet Explorer**](https://store.chipkin.com/products/tools/cas-bacnet-explorer):

1. **Discover** - send a **Who-Is**. The device replies with **I-Am** from
   instance **389012** (vendor **389**). It also broadcasts an I-Am at start-up.
2. **Browse the object model** - the device shows six objects: the Device
   (`Chipkin Example B-ACCR`), three base inputs, Credential Data Input (`Flax`), and the
   Network Port (`Vermilion`). Reading the Device's `Object_List` returns all six.
3. **Read the Device** - ReadProperty `389012` -> `Object_Name` returns
   `"Chipkin Example B-ACCR"`; `Protocol_Revision` returns `30`; `Description` returns the
   profile description string.
4. **Read Credential Data Input 1** - ReadProperty `Present_Value` returns a
   `BACnetAuthenticationFactor` whose Format-Type is `UNDEFINED` (0) - "no
   credential", the Blocked Example gap above - with the current card ID in its
   value field; `Supported_Formats` returns one entry
   (`simple-number32`); `Update_Time` returns the wall-clock moment the card
   last changed; `Reliability` returns `no-fault-detected`.
5. **SubscribeCOV on Analog Input 1** - subscribe (confirmed, then separately
   unconfirmed) to `Present_Value`. Confirm the **initial** notification
   arrives immediately, carrying `Present_Value` and `Status_Flags`. Press the
   up/down key on the running device; confirm a **change notification**
   arrives with the new value. Subscribe with a short lifetime and confirm the
   subscription **expires** when it elapses.
6. **SubscribeCOV on Credential Data Input 1** - subscribe to `Update_Time`
   (the property this object type's plain SubscribeCOV actually monitors) and
   confirm the **initial** notification carries `Present_Value` **and**
   `Update_Time`. Press up/down again and confirm a change notification for
   the new card.
7. **WriteProperty** `Out_Of_Service` = `true` on Analog Input 1; re-read it
   back as `true`. Now WriteProperty `Present_Value` = 30.0 on it: accepted,
   and it reads back 30.0 until `Out_Of_Service` is `false` again (BACnet
   requires an input's `Present_Value` to be writable while it is out of
   service). **Confirm the profile boundary** - while an object is in service,
   a WriteProperty to its `Present_Value` is rejected (write-access-denied).
8. **DeviceCommunicationControl** - start the example with
   `--dcc-password olive`. Send `disable-initiation` with a wrong
   password: Error SECURITY / `password-failure`. Send it with the password
   `olive`: SimpleACK, and while it lasts a subscription from step 5 gets no
   notification, though the device still answers reads. Send `enable` with
   the password to resume.

For a property-by-property review against the conformance statement, and the
reasoning behind the SubscribeCOV subtleties above, see
[TUTORIAL.md](TUTORIAL.md).

## Wire Tests

The **Wire Tests** are the checks above, automated: Python scripts that start the
example and act as a BACnet client, talking to it over BACnet/IP (UDP) from
outside, as a real controller would. Here the client discovers the device -
Who-Is, the Device's `Object_List`, then for every object its `Property_List`
and a ReadProperty of every property it lists - and then writes, subscribes and
sends DeviceCommunicationControl. Every read must come back as a value; an
Error, Reject or Abort fails the run. Python 3 standard library only:

```bash
python3 tests/run_wire_tests.py --exe build/BACnetExampleBACCR          # Linux/macOS
python tests\run_wire_tests.py --exe build\Release\BACnetExampleBACCR.exe   # Windows
```

| Script | What it proves |
|---|---|
| `discovery_test.py` | Every listed property of every object reads as a value |
| `configuration_test.py` | `--deviceID` and `--deviceName` set the Device's identity; `--help` lists the options the example reads, `--dcc-password` among them |
| `out_of_service_test.py` | While an input is out of service its `Present_Value` (`Reliability` on the Credential Data Input) is writable, and not before |
| `out_of_service_cov_test.py` | An `Out_Of_Service` write notifies the object's COV subscribers, after the SimpleACK |
| `dcc_test.py` | Started with `--dcc-password olive`: DeviceCommunicationControl with a wrong or missing password is refused SECURITY / `password-failure`; with the right one, `disable-initiation` stops COV notifications and `enable` resumes them |

It ends with `ALL WIRE TESTS PASSED` (exit 0). CI runs it on Linux after the
smoke test. [tests/README.md](tests/README.md) says what each check proves. It
does not test reporting a credential: its Format-Type cannot be reported yet
(see the Blocked Example note at the top).

## The BACnet profile example series

<!-- PROFILE-TABLE:BEGIN (the same table is in every example repository: change them all together) -->
There is one example repository per standardized device profile in ASHRAE 135-2024 Annex L. An example marked ⛔ is blocked: the stack cannot yet perform that profile's function through its public API, and the example's README says what it does today. Pick the profile your device claims, then the language you build in. "Ask" means the example hasn't been built yet for that language - [contact Chipkin](https://store.chipkin.com/contact-us) if you need one.

### Controllers (Annex L.4)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-SS**](https://bacnetstack.com/documentation/profiles/b-ss/) Smart Sensor | [B-SS-CPP](https://github.com/chipkin/BACnetProfileExample-B-SS-CPP) | [B-SS-Node](https://github.com/chipkin/BACnetProfileExample-B-SS-Node) | [B-SS-CS](https://github.com/chipkin/BACnetProfileExample-B-SS-CS) | [B-SS-Rust](https://github.com/chipkin/BACnetProfileExample-B-SS-Rust) | [B-SS-Python](https://github.com/chipkin/BACnetProfileExample-B-SS-Python) | [B-SS-Go](https://github.com/chipkin/BACnetProfileExample-B-SS-Go) |
| [**B-SA**](https://bacnetstack.com/documentation/profiles/b-sa/) Smart Actuator | [B-SA-CPP](https://github.com/chipkin/BACnetProfileExample-B-SA-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ASC**](https://bacnetstack.com/documentation/profiles/b-asc/) Application Specific Controller | [B-ASC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ASC-CPP) | [B-ASC-Node](https://github.com/chipkin/BACnetProfileExample-B-ASC-Node) | Ask | Ask | Ask | Ask |
| [**B-AAC**](https://bacnetstack.com/documentation/profiles/b-aac/) Advanced Application Controller | [B-AAC-CPP](https://github.com/chipkin/BACnetProfileExample-B-AAC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-BC**](https://bacnetstack.com/documentation/profiles/b-bc/) Building Controller | [B-BC-CPP](https://github.com/chipkin/BACnetProfileExample-B-BC-CPP) | Ask | Ask | Ask | Ask | Ask |

### Life safety controllers (Annex L.5)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-LSC**](https://bacnetstack.com/documentation/profiles/b-lsc/) Life Safety Controller | [B-LSC-CPP](https://github.com/chipkin/BACnetProfileExample-B-LSC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ALSC**](https://bacnetstack.com/documentation/profiles/b-alsc/) Advanced Life Safety Controller | [B-ALSC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ALSC-CPP) | Ask | Ask | Ask | Ask | Ask |

### Access control controllers (Annex L.6)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-ACC**](https://bacnetstack.com/documentation/profiles/b-acc/) Access Control Controller | [B-ACC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ACC-CPP) ⛔ blocked on stack #2150, #2044 | Ask | Ask | Ask | Ask | Ask |
| [**B-AACC**](https://bacnetstack.com/documentation/profiles/b-aacc/) Advanced Access Control Controller | [B-AACC-CPP](https://github.com/chipkin/BACnetProfileExample-B-AACC-CPP) ⛔ blocked on stack #2150, #2044 | Ask | Ask | Ask | Ask | Ask |

### Lighting controllers (Annex L.11)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-LD**](https://bacnetstack.com/documentation/profiles/b-ld/) Lighting Device | [B-LD-CPP](https://github.com/chipkin/BACnetProfileExample-B-LD-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-LS**](https://bacnetstack.com/documentation/profiles/b-ls/) Lighting Supervisor | [B-LS-CPP](https://github.com/chipkin/BACnetProfileExample-B-LS-CPP) | Ask | Ask | Ask | Ask | Ask |

### Elevator controllers (Annex L.13)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-EM**](https://bacnetstack.com/documentation/profiles/b-em/) Elevator Monitor | [B-EM-CPP](https://github.com/chipkin/BACnetProfileExample-B-EM-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-EC**](https://bacnetstack.com/documentation/profiles/b-ec/) Elevator Controller | [B-EC-CPP](https://github.com/chipkin/BACnetProfileExample-B-EC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-AEC**](https://bacnetstack.com/documentation/profiles/b-aec/) Advanced Elevator Controller | [B-AEC-CPP](https://github.com/chipkin/BACnetProfileExample-B-AEC-CPP) | Ask | Ask | Ask | Ask | Ask |

### Authentication and authorization (Annex L.14)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-AS**](https://bacnetstack.com/documentation/profiles/b-as/) Authorization Server | [B-AS-CPP](https://github.com/chipkin/BACnetProfileExample-B-AS-CPP) ⛔ blocked on stack #2043 | Ask | Ask | Ask | Ask | Ask |

### Miscellaneous (Annex L.7, combinable with any one family)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-BBMD**](https://bacnetstack.com/documentation/profiles/b-bbmd/) Broadcast Management Device | [B-BBMD-CPP](https://github.com/chipkin/BACnetProfileExample-B-BBMD-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ACDC**](https://bacnetstack.com/documentation/profiles/b-acdc/) Access Control Door Controller | [B-ACDC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ACDC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ACCR**](https://bacnetstack.com/documentation/profiles/b-accr/) Access Control Credential Reader | [B-ACCR-CPP](https://github.com/chipkin/BACnetProfileExample-B-ACCR-CPP) ⛔ blocked on stack #3934 | Ask | Ask | Ask | Ask | Ask |
| [**B-RTR**](https://bacnetstack.com/documentation/profiles/b-rtr/) Router | [B-RTR-CPP](https://github.com/chipkin/BACnetProfileExample-B-RTR-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-GW**](https://bacnetstack.com/documentation/profiles/b-gw/) Gateway | [B-GW-CPP](https://github.com/chipkin/BACnetProfileExample-B-GW-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-DAP**](https://bacnetstack.com/documentation/profiles/b-dap/) Device Address Proxy | [B-DAP-CPP](https://github.com/chipkin/BACnetProfileExample-B-DAP-CPP) ⛔ blocked on stack #2032 | Ask | Ask | Ask | Ask | Ask |
| [**B-SCHUB**](https://bacnetstack.com/documentation/profiles/b-schub/) BACnet/SC Hub | [B-SCHUB-CPP](https://github.com/chipkin/BACnetProfileExample-B-SCHUB-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-GENERAL**](https://bacnetstack.com/documentation/profiles/b-general/) General device (Annex L.8) | *(satisfied by every example above)* | — | — | — | — | — |

### Operator interfaces and workstations (Annex L.1–L.3, L.9–L.10, L.12)

Client-side profiles.

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-OD**](https://bacnetstack.com/documentation/profiles/b-od/) Operator Display | [B-OD-CPP](https://github.com/chipkin/BACnetProfileExample-B-OD-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-OWS**](https://bacnetstack.com/documentation/profiles/b-ows/) Operator Workstation | planned | — | — | — | — | — |
| [**B-AWS**](https://bacnetstack.com/documentation/profiles/b-aws/) Advanced Operator Workstation | planned | — | — | — | — | — |
| [**B-XAWS**](https://bacnetstack.com/documentation/profiles/b-xaws/) Extended Advanced Operator Workstation | planned | — | — | — | — | — |
| [**B-LSAP**](https://bacnetstack.com/documentation/profiles/b-lsap/) Life Safety Annunciator Panel | planned | — | — | — | — | — |
| [**B-LSWS**](https://bacnetstack.com/documentation/profiles/b-lsws/) Life Safety Workstation | planned | — | — | — | — | — |
| [**B-ALSWS**](https://bacnetstack.com/documentation/profiles/b-alsws/) Advanced Life Safety Workstation | planned | — | — | — | — | — |
| [**B-ACSD**](https://bacnetstack.com/documentation/profiles/b-acsd/) Access Control Security Display | planned | — | — | — | — | — |
| [**B-ACWS**](https://bacnetstack.com/documentation/profiles/b-acws/) Access Control Workstation | planned | — | — | — | — | — |
| [**B-AACWS**](https://bacnetstack.com/documentation/profiles/b-aacws/) Advanced Access Control Workstation | planned | — | — | — | — | — |
| [**B-LOD**](https://bacnetstack.com/documentation/profiles/b-lod/) Lighting Operator Display | planned | — | — | — | — | — |
| [**B-ALWS**](https://bacnetstack.com/documentation/profiles/b-alws/) Advanced Lighting Workstation | planned | — | — | — | — | — |
| [**B-LCS**](https://bacnetstack.com/documentation/profiles/b-lcs/) Lighting Control Station | planned | — | — | — | — | — |
| [**B-ALCS**](https://bacnetstack.com/documentation/profiles/b-alcs/) Advanced Lighting Control Station | planned | — | — | — | — | — |
| [**B-ED**](https://bacnetstack.com/documentation/profiles/b-ed/) Elevator Display | planned | — | — | — | — | — |
| [**B-EWS**](https://bacnetstack.com/documentation/profiles/b-ews/) Elevator Workstation | planned | — | — | — | — | — |
| [**B-AEWS**](https://bacnetstack.com/documentation/profiles/b-aews/) Advanced Elevator Workstation | planned | — | — | — | — | — |

⛔ = Blocked Example (blocked on the named stack gap). "Ask" = not yet built for that language; contact Chipkin if you need it. Profile definitions: ANSI/ASHRAE 135-2024 Annex L, and each profile's page on <https://bacnetstack.com/profiles/>. BIBB definitions: Annex K. Get the stack: <https://store.chipkin.com/services/stacks/bacnet-stack>.
<!-- PROFILE-TABLE:END -->

## References

- **ANSI/ASHRAE Standard 135** (BACnet) - the protocol standard. Object model
  (Clause 12), services (Clause 15), BACnet/IP (Annex J), device profiles
  (Annex L). Purchase / preview via the [ASHRAE store](https://www.ashrae.org/technical-resources/standards-and-guidelines).
- **What is BACnet?** - the BACnet primer:
  <https://bacnetstack.com/documentation/getting-started/bacnet-primer/>.
- **CAS BACnet Stack documentation** - <https://bacnetstack.com/documentation/>.
- **CAS BACnet Stack** - product page:
  <https://store.chipkin.com/services/stacks/bacnet-stack>.
- **CAS BACnet Explorer** - client for testing this device:
  <https://store.chipkin.com/products/tools/cas-bacnet-explorer>.
- **Shared helper used by this example** - [`common/README.md`](common/README.md).

See also [TUTORIAL.md](TUTORIAL.md), [docs/PICS.md](docs/PICS.md),
[TODO.md](TODO.md) and [CHANGELOG.md](CHANGELOG.md).
