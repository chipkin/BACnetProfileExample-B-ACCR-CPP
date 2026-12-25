# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Updated to CAS BACnet Stack 6.x `1cafa459` (6.4.0, 2026-12-25); no example code
  changed. The PICS Firmware Revision is now 6.4.0.0.
- **VeriBACnet project** refreshed on stack 6.4.0: 84 tests selected, was 75. The run on 2026-12-25 (VeriBACnet 0.22.0, unattended): 63 PASS, 21 SKIP, 0 FAIL.
  `tests/veribacnet/RESULTS.md` still describes an earlier run.
- **No longer a Blocked Example.** Credential Data Input 1 uses the stack's
  Credential Data Input API (CAS BACnet Stack 6.2.0 and later, stack #3934):
  `BACnetStack_AddCredentialDataInputObject` makes the stack hold the object,
  `BACnetStack_SetCredentialDataInputSupportedFormats` and
  `..._SupportedFormatClasses` list `simple-number32` with class 0, and the
  up/down keys report each card with `BACnetStack_PushCredentialDataInputFactor`.
  `Present_Value` now carries Format-Type `simple-number32` (it was always
  `UNDEFINED`), every card sends its own COV notification (two in one second
  sent one), and `Present_Value` is writable while the object is out of
  service. Until the first card, `Present_Value` is `UNDEFINED` with an empty
  value; `Update_Time` is a sequence number, not a time of day.
- `Supported_Format_Classes` (optional) is enabled on Credential Data Input 1.
- The OctetString branch for `Present_Value`, the `GetPropertyTime` and
  `GetPropertyAuthenticationFactorFormat` callbacks and the
  `Supported_Formats` array-length branch are removed: the stack serves those
  properties now. The Device `Description` no longer says "Blocked Example".
- Wire Tests: new `tests/credential_cov_test.py` (a card reaches a COV
  subscriber as `simple-number32`; two cards in one second give two
  notifications; a card is ignored while out of service; the key-driven part
  runs on Linux/macOS). `tests/out_of_service_test.py` checks the Credential
  Data Input's `Present_Value` write instead of reporting a `[KNOWN GAP]`.
- README, TUTORIAL, TODO, AGENTS, docs/PICS.md, docs/objects.json and
  tests/README describe the stack-held Credential Data Input; the Blocked
  Example note is gone.

## [1.2.0] - 2026-12-09

### Added

- **`--dcc-password <string>`** sets the DeviceCommunicationControl password
  (default `""`, no password required), as in the rest of the series; `--help`
  lists it, and the start-up says when one is set (never what it is).

### Changed

- The DeviceCommunicationControl callback checks the password with
  `CASExampleHelper::PasswordMatches()` (common/ 3.7.0) instead of its own
  byte loop. `tests/dcc_test.py` starts the example with
  `--dcc-password olive`; `tests/configuration_test.py` expects
  `--dcc-password` in `--help`.
- `tests/discovery_test.py` describes its three Network Port reads instead of
  citing issue numbers.
- README names the vendored `common/` helper 3.7.0.
- Updated to CAS BACnet Stack 6.x `343774c8` (6.3.0, 2026-12-09). The PICS
  Firmware Revision is now 6.3.0.0, and the VeriBACnet project (device snapshot,
  EPICS and IUT description) is re-captured from the 6.3.0 build.
- **README** in the series' section order, with links to bacnetstack.com (the
  B-ACCR profile, each BIBB, building, presets, troubleshooting,
  DeviceCommunicationControl, the references) and the regenerated profile
  table. The Blocked Example note lists the third symptom (Credential Data
  Input 1's `Present_Value` cannot be written while out of service), and the
  WriteProperty row says plainly what is writable and when. The Build section
  names the `STACK_OPTION_PROFILE_B_ACCR` preset and what it leaves out.
- **main.cpp** sections numbered 1..5 by what they do (no section 0); the
  property-callback, Network Port, COV ("How to make a property
  COV-subscribable") and run-loop comments link the matching bacnetstack.com
  pages; a static_assert keeps the Description within 255 octets.
- **TODO, TUTORIAL, PICS, objects.json, tests/README, AGENTS:** plain words
  ("the stack's public API"), no private stack links, internal tool runs,
  history notes or internal stack file names; copy-source notes moved to
  AGENTS.md. `docs/plan.md` removed.
- `common/` 3.7.0 also keeps the device clock it hands the stack
  (`SetClockOffsetSeconds`, `GetDeviceTime`), for the examples that execute
  TimeSynchronization; this example does not, so nothing changes here.
- `wiretest/` (the series' shared test harness) updated from 0.6.0 to 0.7.0. It
  only adds helpers; the Wire Tests are unchanged.
- CI: the checkout no longer leaves the access token in `.git/config`
  (`persist-credentials: false`). The Wire Tests step is named "Wire Tests": it
  runs every script in `tests/`, not only discovery.
- docs/PICS.md gives Firmware Revision 6.1.2.0, the stack this example is built
  on.

### Fixed

- **DM-DCC-B, which B-ACCR requires, is implemented** (#10): the
  DeviceCommunicationControl service is enabled, its callback checks the
  password (set with `--dcc-password`) and a wrong or missing password is refused SECURITY / password-failure. The
  README, PICS and main.cpp header list it, and `tests/dcc_test.py` checks it.
- The dead Network Port `APDU_Length` branch in `GetPropertyUnsignedInteger`
  is removed: the stack answers it.
- The Get-callback comment no longer says a declined `Object_Name` reads
  "undefined" (it reads `Object <type>,<instance>`).
- **The VeriBACnet project matches this build again**, so its 7.1.1 and 7.1.3
  pass (they failed). The device snapshot is re-captured; the EPICS and IUT
  description give Firmware_Revision 6.1.2.0 (they had 6.0.23.0), and the EPICS
  lists the Network Port's BBMD_Accept_FD_Registrations,
  BBMD_Broadcast_Distribution_Table and BBMD_Foreign_Device_Table, which stack
  6.1.2 lists on every BACnet/IP port it can make a BBMD (Table 12-71.3,
  footnote 4).
- The VeriBACnet project lists DM-DCC-B and DeviceCommunicationControl, which
  the example has executed since the 2026-12-04 decisions, and the EPICS gives
  the Device's current Description and Protocol_Services_Supported.

## [1.1.1] - 2026-11-02

Built on CAS BACnet Stack 6.x (`1e7dffe2b`).

This is still a **Blocked Example**, blocked on
[chipkin/cas-bacnet-stack#3934](https://github.com/chipkin/cas-bacnet-stack/issues/3934):
every read of the Credential Data Input's `Present_Value` still reports "no
credential".

### Changed

- **CAS BACnet Stack updated** to 6.x (`1e7dffe2b`). At this version the stack
  no longer gives the example an address for a broadcast it sends on its own,
  such as the I-Am that answers a Who-Is; the vendored helper chooses it (next
  item).
- **Vendored `common/` updated to 3.6.1.** A broadcast the stack sends without
  a destination address (a network layer message, or an unconfirmed I-Am or
  I-Have) is broadcast on the subnet and also sent unicast to the last client
  heard from on another UDP port of the same host, so a tool running beside
  the example still hears the answer. Event notifications and BBMD-forwarded
  messages are not copied. See `common/CHANGELOG.md`.
- **README and PICS** name the new stack version; the profile example table is
  the same in every example, with the five blocked examples marked with their
  open stack issue.
- **TODO.md** brought up to date for this version.

## [1.1.0] - 2026-10-27

This is a **Blocked Example**. The CAS BACnet Stack cannot yet report a presented
credential through its customer interface. See the note at the top of the README.

- **Does today:** a discoverable BACnet/IP device with Analog Input, Binary Input,
  Multi-state Input, Credential Data Input and Network Port objects. It answers
  ReadProperty, WriteProperty, Who-Is and SubscribeCOV.
- **Does not do today:** every read of Credential Data Input 1 `Present_Value`
  says "no credential" (Format-Type 0, cl. 12.36.4), because the real format type
  cannot be set. Two card presentations in the same second produce one COV
  notification, since `Update_Time` has one-second resolution. A write to the
  Credential Data Input's `Present_Value` is not possible.

Built on CAS BACnet Stack 6.x (`69b6249f`, 6.0.23).

### Added

- **`--deviceName <text>`** sets the Device's `Object_Name` at start-up (1 to 255
  bytes). The default, "Chipkin Example B-ACCR", is unchanged and the name cannot
  be written over BACnet. `--help` now lists only the options this example reads,
  and `--xml` (print each frame as XML) works.
- **Automated self-tests** under `tests/`: discovery, configuration, and
  out-of-service tests.
- **TUTORIAL.md** (the SubscribeCOV pattern, extending the example,
  troubleshooting) and **docs/PICS.md** (Annex A style).

### Changed

- **Device renamed** from "Rainbow" to "Chipkin Example B-ACCR" so examples on one
  network can be told apart. Object names such as "Bronze" are unchanged.
- **Build now compiles the stack source directly into the executable**:
  `cmake -B build -S .` then `cmake --build build --config Release` on every
  platform; the separate static-library step is gone.
- **Protocol_Revision is 30** (the documentation said 24), and segmentation is
  `segmented-both` (the PICS said none).
- **PICS Database_Revision is 6**, as the stack counts the objects added at
  start-up (cl. 12.11).

### Fixed

- **Taking an input out of service now notifies its COV subscribers**, as clause
  13.1 requires for a `Status_Flags` change.
- **An input's `Present_Value` is writable while it is out of service**
  (cl. 12.2.4); a Multi-state value outside 1..`Number_Of_States` is refused.
- **Analog Input 1 has `COV_Increment`** (1.0), as cl. 12.2.16 requires for COV.
- **Application_Software_Version and Firmware_Revision** report the real build
  version and stack version instead of a fixed "1.0.0".
- **Requests no longer go unanswered on Windows** in rare timing cases (shared
  `common/` 3.5.0).

## [1.0.0] - 2026-09-15

### Added

- Initial **B-ACCR (Access Control Credential Reader)** profile example in C++,
  built on CAS BACnet Stack 6.x (`abd4cee1`, 6.0.21).
- **DS-RP-B / DS-WP-B:** ReadProperty on every object; WriteProperty of
  `Out_Of_Service` on the four input objects.
- **DS-COV-B:** confirmed and unconfirmed SubscribeCOV on Analog Input 1 "Bronze"
  and Credential Data Input 1 "Flax", with the stack notified of each value change
  (the up/down keys).
- **DS-ACCDI-B:** Credential Data Input 1 serves `Present_Value`,
  `Supported_Formats` (simple-number32), `Update_Time` and `Reliability`.
- **DM-DDB-B / DM-DOB-B:** Who-Is/I-Am and Who-Has/I-Have.
- Objects: Analog Input 1 "Bronze", Binary Input 1 "Emerald", Multi-State Input 1
  "Hot Pink", Credential Data Input 1 "Flax", Network Port 1 "Vermilion".
- Note: for a Credential Data Input the stack monitors `Update_Time`, not
  `Present_Value`, for SubscribeCOV (135-2024 Table 13-1). The example makes
  `Update_Time` the COV trigger; notifications still carry `Present_Value`.
