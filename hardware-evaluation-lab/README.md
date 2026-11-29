# Hardware Evaluation Laboratory (HWLAB)

Status: v0.1 implementation candidate, 29 November 2026. Mock-only qualification; physical execution and independent review remain outstanding. Parent tracker: [#13](https://github.com/techrote/embedagent-toolkit/issues/13).

## Responsibility

HWLAB provides reusable local campaign execution, measurement, evidence and acceptance tooling for embedded projects. [devboard-resetaboot](../devboard-resetaboot/README.md) remains the sole planned supervisor and board-control layer. Consume its qualified boardctl interface and existing identity/lease policy. Until it is available, use explicitly recorded owner-performed hardware actions; a mock cannot stand in for physical evidence.

## Architecture

| Layer | Responsibility |
|---|---|
| Campaign specification | Versioned declarative steps, required capabilities, expected artifacts, thresholds and stop conditions |
| Local binding | Private owner-approved device/endpoint identity, allowed operations, expiry and recovery requirements |
| Executor | Preflight, lease, typed actions, explicit deadlines, failure handling, ordered receipts |
| Board control | Qualified Resetaboot interface; independent target USB connection; no alternate GPIO controller |
| Measurement | USB enumeration, CDC protocol, explicit UAC endpoint capture, telemetry, timestamps, endurance |
| Analysis | Offline receipt validation, PCM integrity, continuity, metrics and comparison |
| Acceptance | Independent technical review and separate owner listening/hardware decisions |

A campaign definition can be shared; a local binding cannot be inferred from it. No cloud execution or remote board access is assumed. Use mock-only normal CI.

## Milestones and ownership

| Work package | Dependency and outcome |
|---|---|
| [#14 HWLAB-001](https://github.com/techrote/embedagent-toolkit/issues/14) | M0: schema and policy, synthetic positive/negative witnesses |
| [#15 HWLAB-002](https://github.com/techrote/embedagent-toolkit/issues/15) | M1–M2: typed campaign runner and qualified boardctl integration |
| [#16 HWLAB-003](https://github.com/techrote/embedagent-toolkit/issues/16) | M1: Windows-first USB/CDC/UAC measurement adapters |
| [#17 HWLAB-004](https://github.com/techrote/embedagent-toolkit/issues/17) | M2–M3: MICROVOX and LPC-SPEAK physical campaign |
| [#18 HWLAB-005](https://github.com/techrote/embedagent-toolkit/issues/18) | M1–M4: offline evidence validation, packaged evaluator, owner guide, CYD/FM-1 extension |

M0 must establish the contracts before irreversible integration decisions. M1 adapters and executor can proceed in parallel against frozen mock interfaces. M2 must not claim a qualified boardctl path until Resetaboot supplies one. M3 requires separately authorized, positively identified hardware. M4 reuses the verified runner and campaign format, not copied per-instrument scripts.

## Implemented source candidate

```text
python hwlab.py doctor
python hwlab.py inventory
python hwlab.py validate campaigns/microvox.json
python hwlab.py plan campaigns/microvox.json
python hwlab.py run campaigns/microvox.json --mock --out private-attempts
python hwlab.py replay receipt-directory
python hwlab.py export receipt-directory
```

Real execution requires explicit local authorization, a target-exclusive lease, and a valid capability/action set. Read-only inventory must avoid opening control lines or triggering DTR/RTS unless known safe. Do not assume USB port names, automatic audio endpoint selection or device ownership.

## Evidence contract

Record campaign/version, application SHA/tree, approved image and archive hashes, flash tuple, tool versions, target identity (private), test step IDs, raw observations, measurement units, timebase and uncertainty, outcome, reason, and recovery status. Write immutable attempt directories and preserve negative evidence. Separate MOCK, COMMAND_ACK, LINE_MEASURED, ROM_SYNC, FLASH_VERIFIED, APPLICATION_WITNESS, AUDIO_CAPTURE, OWNER_LISTENING and HUMAN_ACCEPTANCE. Keep outcome PASS/FAIL/SKIP/NOT_RUN/BLOCKED separate from evidence class. A successful flash or audible PCM is not proof of human intelligibility. Require complete expected-step inventory and reject missing or mismatched receipts.

## First pilot

[USBaudio-ESP32S3 #34](https://github.com/techrote/USBaudio-ESP32S3/issues/34) governs physical authorization. [PR #30](https://github.com/techrote/USBaudio-ESP32S3/pull/30) at kickoff has software-qualified head `beb2ec2848fc8a38d6114e6a23272c74b08365f1`, [run 46262599470](https://github.com/techrote/USBaudio-ESP32S3/actions/runs/46262599470), both no-PSRAM firmware builds and a common 17-item corpus. Re-discover the current qualified head and freeze the actual chosen source/archives. Evaluate each engine's real USB capture/CDC route, lifecycle, timing, resources and sustained playback. No hardware action is authorized by this document.

## Privacy and boundaries

Public code, generic manifests and synthetic fixtures only. Real serial identifiers, machine paths, logs, captures and local authorization bindings remain local/private; optional humacceptance linkage requires explicit permission. No eFuse/security changes, destructive erase, guessed ports, arbitrary GPIO, power switching, unsolicited recording, remote shell or public endpoint. Stop on identity/authorization/lease/flash integrity mismatch or unsafe recovery. Do not expand the hardware scope to mains or unrelated equipment.

Read [the kickoff mission](KICKOFF.md) and the existing Resetaboot [agent instructions](../devboard-resetaboot/AGENTS.md). Use Draft/HOLD and independent exact-head review; no physical PASS without real evidence.

## v0.1 execution boundary

See [local Windows guide](LOCAL-WINDOWS.md) and [binding template](binding.example.json). Both 39-step pilot manifests pin the software-qualified artifacts and all 17 comparative corpus items. The Windows adapter supports exact-ID application CDC/UAC trials only after owner-managed verified installation. Automated reset, boot and flash are blocked until Resetaboot has qualified actuation/lease integration; no live testing is performed by hosted CI. Reconnect/pressure/suspend, precise aligned timing, strict source continuity and owner listening remain separate physical gates. The source ZIP is mock-qualified using the literal PR head; do not mistake a source evaluator for an installable firmware or a physical result.
