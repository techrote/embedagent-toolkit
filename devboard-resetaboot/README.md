# devboard-resetaboot

**Status:** project charter and preliminary reference guides recorded 2026-11-29; implementation, electrical review and physical qualification pending. The example commands are the intended interface, not installed software.

A USB-serial controlled microcontroller supervisor that lets a local coding agent operate the RESET and BOOT buttons of authorized embedded development boards, while each target keeps its own independent programming/logging connection. Initial platform: ESP32-S3 supervisor, ESP32-C3 reduced variant; initial targets: ESP32, S3, C3 and ESP32-2432S028R (CYD). Start with one target, then scale toward eight logical channels only after physical qualification.

![Bench architecture](docs/diagrams/bench.svg)

## Read these first

| Document | Purpose |
|---|---|
| [Architecture and protocol](docs/architecture.md) | Contract for firmware, CLI, agent access, safety and evidence |
| [1 — Parts and electrical preparation](docs/01-hardware-preparation.md) | BOM, signals, exact-board identification, stop conditions |
| [2 — Assemble and connect](docs/02-assemble-and-wire.md) | Illustrated driver wiring and staged electrical checks |
| [3 — Host installation and first target](docs/03-host-and-first-target.md) | Supervisor provisioning, serial identity, read-only boot probe and reset |
| [4 — Commission, troubleshoot and expand](docs/04-commission-and-troubleshoot.md) | Physical acceptance, recovery, multi-target scaling |
| [SuperMini USB-only commissioning](docs/05-supermini-usb-only.md) | Initial diagnostic image and host probe; no target wiring |
| [Agent work instructions](AGENTS.md) | Local-agent behavior, evidence and PR contract |
| [Commissioning record template](docs/commissioning-record.md) | Owner's physical evidence and authorization, keep actual records local |

## Work programme

Principal tracker: [#1](https://github.com/techrote/embedagent-toolkit/issues/1).

| Phase | Work packages |
|---|---|
| M0 — contract and hardware review | [#2 electrical design](https://github.com/techrote/embedagent-toolkit/issues/2), [#3 protocol](https://github.com/techrote/embedagent-toolkit/issues/3), [#9 guide](https://github.com/techrote/embedagent-toolkit/issues/9) |
| M1 — local foundations | [#4 firmware](https://github.com/techrote/embedagent-toolkit/issues/4), [#5 host CLI](https://github.com/techrote/embedagent-toolkit/issues/5), [#8 qualification](https://github.com/techrote/embedagent-toolkit/issues/8) |
| M2 — local autonomous workflows | [#6 build/flash/monitor](https://github.com/techrote/embedagent-toolkit/issues/6), [#7 agent integration](https://github.com/techrote/embedagent-toolkit/issues/7) |
| M3 — owner acceptance | [#10 physical acceptance](https://github.com/techrote/embedagent-toolkit/issues/10), close applicable #8/#9 gates |
| M4 — optional, not required for core | [#11 authenticated bridge](https://github.com/techrote/embedagent-toolkit/issues/11), [#12 expansion/power](https://github.com/techrote/embedagent-toolkit/issues/12) |

### Intended workflow

```text
boardctl doctor
boardctl list --json
boardctl boot cyd-01
# Probe ROM; build and flash only approved images to the identified target.
boardctl reset cyd-01
boardctl monitor cyd-01
```

Release shall include reproducible supervisor binaries, a Windows/Linux CLI, reviewed board profiles, wiring instructions and a local bench evaluator. Agents may perform all software work; initial hardware identification, wiring, electrical inspection and explicit commissioning are human gates. Successful protocol acknowledgement is not proof of bootloader entry or application execution.

## Design boundaries

Low-voltage DC devboards only. No mains, raw remote shell, arbitrary GPIO drive, automatically chosen USB target, destructive flash or fuse writes. Hardware control defaults released. Power switching and remote access are disabled until separately reviewed and opted in. No live bench testing in ordinary hosted PR CI. Never publish machine-specific serial identities, credentials or private logs in this public repository.
