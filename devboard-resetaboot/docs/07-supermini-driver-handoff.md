# Owner / local Codex checklist — driver-only fixture
**Draft/HOLD. No target connection; no target-enabled firmware distributed.** References #2, #4, #9, #10.

- [ ] Identify both boards, vendor/revision/flash size; mark SUPERVISOR and TARGET. Complete [USB-only stage](05-supermini-usb-only.md) on the supervisor first. Verify closure lane and exact artifact provenance before proceeding.
- [ ] Review [electrical reference and BOM](06-supermini-driver-fixture.md); positively identify GPIO0/1, absence of crystal/other loads and G/S/D on exact AO3400A parts. If parts, scope or board identity missing: STOP, NOT_RUN.
- [ ] Both boards and peripherals unpowered for all wiring changes; target unplugged, no GND/EN/BOOT/rail connections to it. Assemble two independent drain loads, 220 Ω gate resistors and 100 kΩ gate pulldowns; temporary 10 kΩ pullups ONLY to supervisor's own 3.3 V. Document disconnected-target proof.
- [ ] Inspect continuity, rail and polarity. Confirm scope grounding, idle voltages and supervisor USB identity. Owner authorizes exact supervisor flash and one pulse at a time. No target flash, no erase-all, no eFuse, no automatic retries.
- [ ] Obtain exact successful CI artifacts, compare source SHA/profile and verify all SHA256SUMS; record ELF build hash from qualification-source.txt. In the extracted artifact, run `py -3 driver_package.py verify . c3-supermini-driver-fixture SOURCE_SHA` with the reviewed full SHA, using Python 3.12; this performs no serial I/O or flash. Local build permitted only from reviewed exact source using pinned IDF v5.4.2; do not change default-disabled supervisor profile.
- [ ] Scope idle, power-up, reboot, ROM/USB update, host loss/reconnect; gate and drain of both channels, voltage and timing. Nominal pulse separately on each load, inspect both drains; repeat only after first measured acceptance. Missing instrumentation => NOT_RUN, not PASS.
- [ ] Preserve local waveform traces, measured min/max voltage, pulse durations, idle levels, observed glitches, board ID/revision, fixture BOM, source/image SHA, app ELF identity, toolchain, session, test date/operator, and outcomes. Keep MACs/serials/private logs local. Remove fixture power, remove temporary pullups before any future target attachment; keep target disconnected.
- [ ] Report physical measurement evidence for independent review; later owner authorization and independent hardware interlock design/qualification are required before attached/unattended operation.

## Local Codex procedure (only after gates above)
Use the USB-only closure kit first. Obtain and verify the successful artifact from the isolated-driver Actions job for the reviewed SHA. This guide does not itself grant authorization. A default build of driver-fixture has GPIO control disabled. The supervisor project is hard-disabled in this delivery. Explicit fixture build only after board/pin/BOM review, with target completely disconnected, in ESP-IDF v5.4.2 shell from repo root:

    cd devboard-resetaboot/firmware/driver-fixture
    idf.py set-target esp32c3
    idf.py -DRESETABOOT_FIXTURE_ENABLE=ON build

Use a fresh build directory if switching profiles; never reuse a stale CMake cache. Verify exact image, profile, SHA256 and identified spare supervisor with actual 4 MB flash, then obtain explicit owner permission before running the following (COM12 is an EXAMPLE only; replace after positive USB identity, don't copy blindly):

    idf.py -p COM12 flash

If manual ROM boot needed, follow USB-only guide; identify actual re-enumerated port, never guess. No other board connected; verify normal reboot and idle gate/drain. Use separate venv, pyserial pinned locally (3.5), run from repo root:

    py -3 -m venv .venv-resetaboot
    .\.venv-resetaboot\Scripts\python.exe -m pip install pyserial==3.5
    .\.venv-resetaboot\Scripts\python.exe devboard-resetaboot/firmware/driver-fixture/probe.py --port COM12 --expect-id MAC_FROM_USB_ONLY --expect-build ELF_SHA256 --operation probe

Replace MAC_FROM_USB_ONLY with actual 12 lowercase hex factory ID, ELF_SHA256 with exact 64 lowercase hex app ELF hash from reviewed manifest or local build. No placeholders may be used as real credentials. Verify reported profile c3-supermini-driver-fixture, target_authorized=false, idle released, active_id=0, enabled_mask=1. This is protocol evidence only. After owner authorizes disconnected-driver measurement with scope armed, run one individually approved command:

    .\.venv-resetaboot\Scripts\python.exe devboard-resetaboot/firmware/driver-fixture/probe.py --port COM12 --expect-id MAC_FROM_USB_ONLY --expect-build ELF_SHA256 --operation pulse-en --confirm-driver-only

For other driver use pulse-boot, separately and only after checking the first trace. No continuous command, arbitrary duration, automatic repetition or boardctl integration. Script refuses profile mismatch, expected build/identity mismatch, active operation, ambiguous terminal, malformed or partial response. Do not retry any ambiguous pulse. If communication lost, observe actual gate/drain, remove USB and inspect before any further action. No physical test automatically runs in CI.

## States and gates
| State | Meaning |
|---|---|
| SOFTWARE_CANDIDATE | Draft source, exact CI not yet confirmed |
| DRIVER_FIXTURE_READY | Exact-head mock tests and all C3 build/artifact checks pass; USB-only closure reconciled and independent review done; NOT an electrical PASS |
| DRIVER_LINES_MEASURED | Owner-approved isolated resistor-load fixture measured on exact hardware, waveform evidence retained |
| TARGET_AUTHORIZED | Separate later explicit owner authorization, exact target profile/electrical review and independent interlock qualification; NOT granted here |

Use HUMAN_REQUIRED / NOT_RUN for missing physical access, parts or instrumentation. No enabling target control, expansion, remote access or power switching in this mission.
