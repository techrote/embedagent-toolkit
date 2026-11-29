# 3 — Host installation and first target

**Interface is planned, not implemented yet.** Do not run boardctl examples until #4–#8 deliver and document the exact release. Commands and paths below are examples, not literal device assignments.

## Step 1 — Provision supervisor alone

1. Identify its exact board and approved profile. Disconnect all target leads.
2. Obtain the exact release manifest, firmware binary and pinned flashing tool; verify hashes and supported supervisor board.
3. Flash using the release's board-specific offsets and tool commands, manually enter supervisor boot mode if necessary. Do not guess offsets or flash a target image onto the supervisor.
4. Restart supervisor and verify HELLO/version, profile and all output states released using the release CLI; perform driver-only checks from [guide 2](02-assemble-and-wire.md).

## Step 2 — Install host tool

Install the released Python package into a local virtual environment using release-supplied instructions and verified hashes. Windows PowerShell and Linux must both be supported. Intended basic checks:

```text
boardctl doctor
boardctl discover --json
boardctl list --json
```

No arbitrary downloads or privileged installs required by default. For serial permissions, use a narrowly authorized OS mechanism; do not disable security policies globally.

## Step 3 — Map devices by actual identity

![Separate USB programming and control paths](diagrams/bench.svg)

Connect supervisor and one target via individual USB data cables. Enumerate devices before/after connecting each. On Windows check Device Manager / Ports and USB devices; on Linux inspect serial enumeration and stable by-id/by-path where available. Confirm which port is supervisor and target; never choose by COM number alone. Record model/revision, USB identifiers/topology, supervisor ID, channel and logical alias. For native USB, capture expected ROM and application identities. Keep the actual registry local.

Commission only the verified alias via the final CLI registration/authorization procedure. Never activate unknown targets.

## Step 4 — First read-only boot probe

After electrical checks and authorization:
```text
boardctl status cyd-01 --json
boardctl boot cyd-01 --json
```

![Boot pulse sequence](diagrams/boot-timing.svg)

Confirm release of both lines and correct target USB enumeration. Then run a read-only probe using the pinned esptool release (example modern syntax; substitute the **verified target** port, not the supervisor port):

```powershell
esptool --port COM12 --before no-reset --after no-reset flash-id
```

See [reset mode options](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/advanced-options.html). This probes the target without writing a firmware image; some versions may load a RAM stub. Check pinned options/transport, use a ROM-only probe where supported and verify chip identity. Closing or opening serial may still change DTR/RTS; inspect actual behavior. A command ACK is not ROM sync. If no response, check target power, port identity, boot strap constraints and UART/native USB path before retrying.

## Step 5 — Normal reset and witness

```text
boardctl reset cyd-01 --json
boardctl monitor cyd-01
```

Confirm existing application returns with its expected witness (boot log, version or known functionality). For native USB wait for bounded re-enumeration and verify identity. Do not assume port names persist. Close monitor before any flashing operation.

Only after read-only commissioning passes may the owner explicitly authorize a known diagnostic image, approved offsets and flash verification. Use the final release workflow; no erase-all, eFuse changes or security modifications. Keep backup/recovery plan for valuable firmware.

## Step 6 — Agent use

Install project-specific AGENTS.md instructions pointing to the approved local boardctl install, alias, allowed workflow and evidence files. Local Codex can invoke it if granted narrow serial/tool permissions. Use target leases and release on cancellation. Agent should return HUMAN_REQUIRED if wiring, local access or authorization is missing. Cloud agents cannot access this USB bench without a separately authorized local bridge.

Next: [physical acceptance](04-commission-and-troubleshoot.md).
