# BOARDCTL-ORCHESTRATION-001 — mock-only host transaction v1

**Draft/HOLD.** References #5–#8. Inherited #21 at `cae7dad3714806e55dce066cff9483cb4791ef68`; #19 at `76eefb74f7be379515f6f897a56f7bc01234e2c0`. Reconciled the non-overlapping USB recovery delta at #21 `88109f1d855182a2433a05dbf4e86480ba7c9130`. Read-only HWLAB #20 at `586fa5ed3ec67f1d8a671474314a2e7f18055c2c`. The existing diagnostic CLI, shared serial protocol, physical firmware, USB packaging and HWLAB source remain unchanged. No physical authorization, GPIO actuation or physical evidence exists here.

## Run it

From the checkout root with Python 3.10+ (standard library only for the mock):

```text
python devboard-resetaboot/host/boardtxn.py doctor
python devboard-resetaboot/host/boardtxn.py demo
python -m unittest discover -s devboard-resetaboot/host/orchestration_tests -v
```

On Windows use `py -3` if appropriate. The demo generates **non-firmware** synthetic files, registry and exact mock manifest beneath the current user's home directory `.resetaboot/fixtures/<unique-id>/`. It reserves the mock supervisor and target, then performs a complete synthetic transaction and closes the mock monitor. Output gives the attempt directory and ordered results; `receipt.json` and individual stage receipts are there. Do not flash any demo file. No USB enumeration, port opens, external command execution or shell is performed by this CLI.

Dry-run a generated demo or a manually reviewed synthetic fixture using:

```text
python devboard-resetaboot/host/boardtxn.py plan --registry PRIVATE/registry.json --manifest PRIVATE/manifest.json --artifacts PRIVATE
python devboard-resetaboot/host/boardtxn.py run --registry PRIVATE/registry.json --manifest PRIVATE/manifest.json --artifacts PRIVATE
```

Replace PRIVATE with the actual fixture directory below the user's home `.resetaboot`. A plan validates policy and artifact bytes, emits typed stage/deadline/build/esptool planning data, and does not acquire hardware or locks. The mock run verifies bytes again before the mock build/write/verify, does not run the planned build or esptool process, and rejects any non-MOCK mode. `live` always exits 2 with HUMAN_REQUIRED.

## Registry and owner gate

The checked-in [registry template](../host/registry.orchestration.example.json) is deliberately uncommissioned and invalid for execution. Do not put real values in it or commit a real registry. Use the generated synthetic registry to learn the v1 fields. The eventual live commissioning flow needs independently verified exact model/revision, physical topology and USB identity for both roles, supervisor build/profile/channel/capabilities, distinct target identity in ROM and app (including a positive board-specific witness when serial is missing), flash size, generated flash offsets/digests and approved project/build/source/witness. It must add time-bounded owner authorization separately from enrollment, and require actual qualified physical firmware and a reviewed physical adapter. There is no live enrollment/commissioning operation in v1.

The initial schema permits one supervisor per target, no duplicate role/topology/device/serial bindings, exact C3 4 MiB synthetic profile, exact ordered operation allowlist, and exact approved project definition (name, source, build adapter/version, chip, image basename/size/digest/offset tuple, application witness). It rejects unknown fields, invalid JSON, duplicate keys, nonfinite numbers, traversal, unsupported chips, overlapping erase sectors and offsets outside flash. The mock cannot authorize any physical operation even with a hand-edited manifest.

## Exclusive ownership and recovery

All cooperating workers under the same OS account use one canonical home-root `.resetaboot/leases`. The lease takes sorted role-independent SHA-256 keys for supervisor and target topology, device key and available USB serials; app and ROM changes do not release ownership. Kernel locks are nonblocking (POSIX flock, Windows msvcrt byte-range locking); lock files persist and must never be deleted or replaced. Expiry/cancellation prevents future steps, not concurrent takeover; close the adapter before releasing. The API assumes a trusted same-account local process, fixed canonical root and no direct bypass. Arbitrary external serial clients, alternate OS accounts or overridden home directories are not controlled by this mock. Before live use, converge on a canonical machine-wide private lease broker/namespace with OS ACLs and verified actual USB/monitor ownership. Do not infer live cross-program exclusivity from this implementation.

Attempt directories are unique, stage/intent files created exclusively and flushed. Before the first simulated mutation a per-identity recovery marker is written; any failed/ambiguous mutation or later failure retains it. A subsequent attempt with any overlapping marker refuses all stages. Never delete active locks. For **synthetic-only** stale marker recovery, close all mock workers, inspect the relevant receipt/intent and move only the corresponding mock marker(s) aside under exclusive ownership; there is deliberately no automatic recovery command. Future physical recovery must re-probe supervisor/session, ROM/application identity, output release and flash state under owner authorization; no blind repeat. Crash and filesystem durability beyond file fsync, actual subprocess cancellation, bounded OS I/O and hardware recovery remain physical adapter qualification gates.

Use OS-account-private directory permissions/ACLs on the home root. Real identity, receipts, paths, tool logs and local authorization must stay outside git; ordinary CI uses only synthetic values. Public exports should include mode, provenance digests, outcomes and evidence labels, not raw device identifiers.

## Planner and execution limits

| Stage | Required synthetic receipt |
| --- | --- |
| identify-supervisor | exact supervisor binding and one match, session fixed |
| identify-app | exact app identity, distinct port |
| build | exact approved source, adapter/version and image tuple |
| close-monitor | monitor closed before ROM/programming |
| boot | terminal COMPLETE, correct channel, commanded lines released |
| identify-rom | independent ROM identity, chip, flash size, ROM sync, expected security state |
| flash | same ROM binding and exact approved tuple, monitor closed |
| verify | independently represented verification of approved tuple |
| reset | terminal COMPLETE, correct session/channel, commanded lines released |
| identify-application | re-enumerated app identity |
| monitor | explicit app monitor ownership |
| diagnose | application-specific source/witness, not USB enumeration alone |

All successful stage evidence is **MOCK**, including fields named simulated_milestone (COMMAND_ACK, ROM_SYNC, FLASH_VERIFIED, APPLICATION_WITNESS). Those are not actual evidence. A failed stage blocks all remaining stages as NOT_RUN. No retry of any mutation; default retries zero. Stage deadline and lease TTL are monotonic checks before/after in-process mock calls. A future real adapter must enforce the actual deadline within blocking I/O and terminate owned subprocesses safely; this runner is not a live watchdog.

ESP-IDF and PlatformIO use fixed build-only argv templates (idf.py build / pio run); no arbitrary shell strings and no invocation today. Live integration must resolve an approved project directory, verify exact source/tree and installed tool version, validate generated IDF/PIO flash metadata against reviewed policy, isolate artifacts from concurrent replacement, and capture build logs, actual exit/status and tool hashes. No assumption that an arbitrary build binary is suitable. Candidate esptool v4.9.0 plan uses fixed `--chip esp32c3 --before no_reset --after no_reset --connect-attempts 1` and explicit port, ROM read_mac / flash_id, write_flash with header values kept, verify_flash. The printed COM999 is a synthetic placeholder, not a discovered port. No force, erase-all, fuse or security-state commands. Reference: [Espressif release-v4 reset options](https://docs.espressif.com/projects/esptool/en/release-v4/esp32c3/esptool/advanced-options.html), [verify_flash](https://docs.espressif.com/projects/esptool/en/release-v4/esp32c3/esptool/advanced-commands.html). CI installs the pin and checks help/options only; actual parser/transport behavior, reset mode, stub reconnect, secure state verification, real flash metadata and DTR/RTS behavior must be reviewed and measured. The planner never executes the argv.

## Stable exit codes

| Code | Meaning |
| --- | --- |
| 0 | valid plan or complete MOCK transaction |
| 2 | invalid/refused input or live request HUMAN_REQUIRED |
| 3 | contention; no adapter operation |
| 4 | failed pre-mutation mock stage |
| 5 | recovery required; no automatic replay |
| 6 | cancellation/expiry before mutation |

Standard argparse misuse exits 2. Missing receipt, malformed terminal, session change, unexpected phase/identity or timeout stops the transaction. Input digest, exact mock project/build/tool-plan metadata, complete ordered stages, cleanup state and physical_acceptance=NOT_RUN distinguish mock execution from qualification.

## Independent review and handoff

See [adapter contract](orchestration-hwlab-v1.md) and [agent instructions](orchestration-agent.md). Reconcile with the live #21 recovery and SUPERMINI-DRIVER capability contract before editing shared modules or installing an entrypoint in pyproject.toml. Do not merge this stack before independent review, owner authorization, and appropriate CI for the exact selected head. Physical firmware, wiring, measurement, live flash, secure-state/identity checks, real subprocess/build adapters, common HWLAB lease, Windows COM and Linux tty behavior all remain NOT_RUN. No remote bridge or power control.
