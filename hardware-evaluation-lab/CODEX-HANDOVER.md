# HWLAB — CODEX PHYSICAL HANDOVER 001

**Execution:** local Codex, Windows; Extra High.  
**Objective:** deliver the first genuine ESP32-S3 USB speech evaluation with HWLAB, starting with MICROVOX, then LPC-SPEAK. This is a focused physical delivery session, not another laboratory architecture programme.

- [HWLAB PR #20](https://github.com/techrote/embedagent-toolkit/pull/20) · [pilot issue #17](https://github.com/techrote/embedagent-toolkit/issues/17)
- [Firmware PR #30](https://github.com/techrote/USBaudio-ESP32S3/pull/30) · [physical authorization issue #34](https://github.com/techrote/USBaudio-ESP32S3/issues/34)

## 1. Freeze and prepare

Rediscover live PR heads, existing physical receipts and CI. Do not restart the implementation or change unrelated branches. Use the following known software-qualified checkpoint unless a newer independently eligible candidate is required and explicitly frozen.

| Item | Exact qualified reference |
|---|---|
| HWLAB source | `088fe4800575f4630fd532017872b4bf1c5f188b` |
| HWLAB CI | [46280654208](https://github.com/techrote/embedagent-toolkit/actions/runs/46280654208), Windows/Linux 2/2 PASS; 23 tests per checkout and extracted package |
| [Windows evaluator ZIP](https://github.com/techrote/embedagent-toolkit/actions/runs/46280654208/artifacts/15317502658) | Outer SHA-256 `edea944c895bfd571e642fb65ca4d04cf260a8039f3b74bafffe1b19b561f467`; inner `59051da585fc400f83fdf6398bfed5c15aff7cc1817acce9d9e4b284f26078d6` |
| Firmware source | `beb2ec2848fc8a38d6114e6a23272c74b08365f1` |
| Firmware CI | [46262599470](https://github.com/techrote/USBaudio-ESP32S3/actions/runs/46262599470), 6/6 PASS |
| [MICROVOX original ZIP](https://github.com/techrote/USBaudio-ESP32S3/actions/runs/46262599470/artifacts/15310607513) | SHA-256 `b64019cb34a7f2a917ab570a4752042690c60da6fe2cd9321815869ee5d5782b` |
| [LPC-SPEAK original ZIP](https://github.com/techrote/USBaudio-ESP32S3/actions/runs/46262599470/artifacts/15310722092) | SHA-256 `83f38112fd5d55dac94167b1db7a4e99e1f990996a041b7bb526584102964fd4` |
| Existing WASAPI recorder source | [PR #28, exact source 12741dfa](https://github.com/techrote/USBaudio-ESP32S3/tree/12741dfa614b7adc75fc99dfcdf9fa002698ad8e/tools/usb_audio_capture) |

Read only the [Windows operator guide](https://github.com/techrote/embedagent-toolkit/blob/088fe4800575f4630fd532017872b4bf1c5f188b/hardware-evaluation-lab/LOCAL-WINDOWS.md) and [firmware physical handover](https://github.com/techrote/USBaudio-ESP32S3/blob/beb2ec2848fc8a38d6114e6a23272c74b08365f1/docs/tts/TTS-FOUNDRY-002-PHYSICAL-HANDOVER.md) before execution. Use original Actions archives (not re-zipped downloads), verify outer/inner hashes and the evaluator manifest. Extract into a clean local work area. Do not store bindings, USB identifiers or captures in Git.

In the extracted evaluator directory:

```powershell
py -3.12 hwlab.py doctor
py -3.12 -m unittest -v test_hwlab
py -3.12 hwlab.py run campaigns/microvox.json --mock --out "$HOME\HWLAB-private\mock"
py -3.12 hwlab.py verify-artifact campaigns/microvox.json "<original MICROVOX ZIP>"
py -3.12 hwlab.py verify-artifact campaigns/lpc-speak.json "<original LPC-SPEAK ZIP>"
py -3.12 hwlab.py inventory
```

Use a dedicated Python environment with pyserial 3.5 if required. Build the pinned recorder in a separate worktree using .NET 8, `dotnet restore --locked-mode`, `dotnet build --no-restore -c Release`, then run its `--self-check`. Do not install drivers, change audio defaults or merge the recorder branch.

## 2. Single owner interaction: identify and authorize

Prepare everything non-actuating first. Present the owner with the exact proposed S3 board/port and existing firmware/recovery situation, the selected target images, and intended actions. Obtain explicit approval for that board under firmware #34 before BOOT/RESET, flash, opening CDC/DTR or recording. Do not infer the device from COM13, an earlier task or USB enumeration alone. Unrelated connected boards remain untouched.

Resetaboot #19/#21 is diagnostic-only at this checkpoint, not a qualified actuation/flash path. HWLAB has no flash command. Use the existing physical handover for approved owner-assisted installation: positively identify the ROM/chip/flash, preserve recovery, verify each artifact/offset and the exact installed image. No erase-all, eFuses, security-state changes, arbitrary GPIO or blind retries. Reidentify the application USB device after installation. If access/approval is absent, finish read-only preparation and report BLOCKED.

Expected application profiles: MICROVOX VID:PID 303A:80B1; LPC-SPEAK 303A:80B2; UAC2 48 kHz stereo PCM16 and CDC protocol v2. Privately verify the exact USB root, CDC PnP/COM and active capture MMDevice identity; the common nonzero Windows ContainerId requirement is intentionally fail-closed. Never substitute the default microphone or a same-named endpoint.

## 3. Short pilot before endurance

Start with MICROVOX. Make a local smoke-only copy of its manifest retaining artifact/inventory/installation preflight, STATUS, one short speech capture, CANCEL and final STATUS. Give it a distinct campaign ID and calculate its actual digest with `hwlab.py validate`. Do not change the committed full pilot or reuse an authorization binding for a different digest.

Complete `binding.example.json` locally for the owner-approved exact device, campaign digest, authorized CDC/capture actions and bounded expiry. Record the actual installation/recovery attestation and complete reviewed recorder file-hash inventory. Use a separate binding for the full manifest and each engine. Execute:

```powershell
py -3.12 hwlab.py run "<local smoke campaign.json>" --live --binding "<private smoke binding.json>" --out "$HOME\HWLAB-private\attempts"
```

Inspect actual ACK/terminal IDs, engine identity, captured PCM, raw/receipt hashes, target counters and cleanup. Require a real non-silent capture of the intended speech, not the mock witness. Run `replay` against the returned attempt; `export` provides a redacted status summary. An INCOMPLETE exit (4) is expected while manual gates remain; distinguish it from FAIL (1) and refusal (2).

If the adapter fails, retain the attempt and diagnose the narrow cause. Fix only demonstrated defects, regression-test and independently qualify the corrective source before another authorized trial. Do not bypass identity checks, relax evidence criteria, reopen an ambiguous endpoint or launch an unbounded retry.

## 4. Complete the two physical campaigns

After short-pilot success and explicit scope approval, run the original 39-step manifest for each engine with its own binding. Preserve the qualified firmware sources; use the actual full 17-item corpus, invalid command/range cases, cancellation and restart, STATUS telemetry and 30-minute endurance per engine. Stop immediately on identity mismatch, unsafe recovery, unexpected command outcome, incomplete capture or invariant failure.

Manual gates not automated by v0.1: physical flash verification; overlapping queue pressure and overlong input; CDC/USB reconnection; suspend/resume and alternate-setting transitions; aligned host cancellation-to-silence and onset timing; listening. Use #34's physical procedure for these separately authorized tests. Current recorder and command clocks are not synchronized; do not invent latency from their independent timestamps. Nonzero WAV and even a successful recording do not establish uninterrupted source PCM or intelligibility. Record actual duration, counters, errors and any limitations; distinguish NOT_RUN from FAIL and PASS. Avoid elaborate new infrastructure unless a specific failed gate requires it.

## 5. Return a concise closure receipt

Keep raw captures, exact device identifiers, local paths and authorization records in the owner's private evidence directory. Post only redacted results to HWLAB #20/#17 and firmware #34: exact source/tool/image pins, per-engine flash/USB/CDC/capture/endurance outcomes, receipt/media hashes, measured results, negative trials, outstanding manual/owner-listening gates and current installed firmware/recovery status. If a physical gate cannot be executed, record why and the precise next owner action.

No automatic merge or Ready transition. Retain Draft/HOLD. Independent review and owner acceptance remain separate. Do not begin unrelated CYD/FM-1 expansion or wait for Resetaboot completion to carry out an otherwise authorized manual-installation pilot.
