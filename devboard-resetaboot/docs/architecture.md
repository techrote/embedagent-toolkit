# Architecture and interface proposal

**Draft contract, not implemented.** The firmware/protocol workers may refine it in #2–#5; any incompatibilities require versioning and documentation.

![Independent USB paths](diagrams/bench.svg)

## Components and trust boundaries

1. Supervisor: dedicated USB connection; ESP32-S3 primary, C3 alternative. Two low-side driver outputs per target; safe-released hardware and firmware. Logical maximum eight channels for initial design, subject to actual pin availability. No BOOT/EN voltage sourced by supervisor.
2. Target: independent USB UART or native USB transport, target-owned pullups, GND and two verified active-low button nets. Existing manual buttons and onboard auto-reset must remain compatible. Board-specific strap constraints are part of profile review.
3. Host: Python/pyserial CLI, local per-installation device registry, OS locks and target lease across build/flash/monitor. Firmware serial transport and target flash transport are separate. Handle USB re-enumeration, exclusive serial access and DTR/RTS behaviour; no fallback to first enumerated port.
4. Agent: local Codex invokes allowlisted CLI commands under a narrow policy. A cloud agent has no inherent physical USB access. Optional authenticated bridge is deferred to #11 and disabled by default; loopback first, owner-controlled transport, allowlisted typed actions, no arbitrary shell.

## Proposed serial v1

115200 baud where a UART bridge requires it; native USB CDC can ignore baud. ASCII bounded newline-delimited request, e.g. `42 BOOT 1`, with a structured JSON-line response containing version, request ID, supervisor identity, channel, action, result, elapsed time and evidence class. Define maximum frame length (initial candidate 512 bytes), finite queues, supported versions and explicit errors. No unsolicited actuation on opening serial.

| Operation | Semantics |
|---|---|
| HELLO / PING | Identify firmware, version and capabilities; read-only |
| LIST / STATUS | Enumerate configured channels; report commanded output states, not actual target execution |
| RESET n | Release BOOT, pulse EN low, release EN |
| BOOT n | Hold BOOT low, pulse EN low, release EN, allow strap settling, release BOOT |
| RELEASE n / ALL | Release control lines, abort pending assertion safely |
| Optional POWER / CYCLE | Reject unless separate qualified capability and owner policy enable it |

![Boot timing](diagrams/boot-timing.svg)

Proposed initial BOOT timing: 100 ms BOOT preassert, 100 ms EN low, 100 ms strap settling after EN release, then BOOT released. RESET candidate: EN low 100 ms. Validate against actual board RC/straps. Set a profile-independent hard assertion ceiling; never support indefinite HOLD. On timeout/abort/watchdog release lines; gate pulldowns protect high-impedance startup/unpowered outputs, not a stuck-high GPIO. Consider external timeout/interlock if fault analysis requires it. Validate initial GPIO latch and reserved pins. Reject unknown channels, malformed frames, unavailable capabilities and concurrent incompatible actions.

## CLI and registry

Illustrative, not currently runnable:
```text
boardctl doctor
boardctl discover --json
boardctl list --json
boardctl status cyd-01 --json
boardctl reset cyd-01 --json
boardctl boot cyd-01 --json
boardctl release cyd-01
boardctl monitor cyd-01
```

A local registry maps logical alias to supervisor identity, channel, exact target model/revision, transport identity (serial/VID/PID/USB topology as available), timing profile and commissioning state. Never store owner-specific identities in git. Refuse ambiguous/missing/moved identity; native USB may have different ROM/application IDs or no stable serial, so require approved physical port mapping and validation where needed.

Control and flashing require target leases, bounded retries and structured errors. Plan a single transaction: reserve target → validate identity → build approved configuration → enter boot → rediscover and verify ROM/chip → flash approved image/offsets → verify → normal reset → collect application-specific witness → release lease. Build-only and ROM-probe-only modes are non-destructive. Separate monitor from flash ownership. Do not retry blindly if USB identity changes. Use pinned esptool options, see [Espressif reset modes](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/advanced-options.html).

## Evidence and access

Receipt classes: MOCK, COMMAND_ACK, LINE_MEASURED, ROM_SYNC, FLASH_VERIFIED, APPLICATION_WITNESS, HUMAN_REQUIRED, NOT_RUN, FAIL. A command acknowledgement is only evidence that the supervisor completed its programmed sequence. A flashed image is not proof of runtime behavior. Physical acceptance uses actual board identity, firmware/source hashes, CLI version, measured line values, timestamps and logs. Only owner-approved diagnostic firmware may be uploaded during commissioning. No destructive flash, security configuration, eFuses, raw GPIO commands or public endpoint.

Optional later features: genuine switched power with backfeed review; I/O expansion with startup safety; authenticated remote bridge; new board families and current telemetry. Each has a separate qualification gate; core local path must not depend on them.
