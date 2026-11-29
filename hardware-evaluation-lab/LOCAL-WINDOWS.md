# HWLAB v0.1 — local Windows evaluator

**Draft/HOLD.** Requires Python 3.12. The public distribution includes no firmware, private binding, capture binaries, audio records, credentials or automatic flashing path. The source qualification campaign is mock-only. Real hardware evaluation needs separately authorized local work.

## 1 — Exercise the lab without hardware

From the extracted directory (paths containing spaces are supported):

```powershell
py -3.12 hwlab.py doctor
py -3.12 hwlab.py validate campaigns/microvox.json
py -3.12 hwlab.py plan campaigns/microvox.json
py -3.12 hwlab.py run campaigns/microvox.json --mock --out "$HOME\HWLAB-private\mock"
py -3.12 -m unittest -v test_hwlab
```

Copy the returned attempt directory path to `hwlab.py replay <attempt>` and `hwlab.py export <attempt>`. The latter prints a redacted summary only. Mock evidence is never a physical result. Attempt directories are not overwritten. Exit codes: 0 valid/mock pass; 1 campaign FAIL; 2 refusal/invalid input; 4 incomplete (manual gates remain). A live campaign intentionally returns incomplete while manual acceptance is outstanding.

## 2 — Check firmware custody (no flash)

Download the **original** ZIP archives from the exact successful run [46262599470](https://github.com/techrote/USBaudio-ESP32S3/actions/runs/46262599470), not a re-zipped directory.

- [MICROVOX 15310607513](https://github.com/techrote/USBaudio-ESP32S3/actions/runs/46262599470/artifacts/15310607513)
- [LPC-SPEAK 15310722092](https://github.com/techrote/USBaudio-ESP32S3/actions/runs/46262599470/artifacts/15310722092)

```powershell
py -3.12 hwlab.py verify-artifact campaigns/microvox.json "$HOME\Downloads\<original-microvox-archive>.zip"
```

The command checks archive SHA-256, exact source, IDF commit, specimen and no-PSRAM target, three image digests, offsets, app digest, DIO 4MB 80 MHz settings and safe ZIP paths. It does not extract or write to a board. Repeat for LPC-SPEAK using its own campaign/ZIP.

## 3 — Prepare a physical pilot, separately authorized

1. Use [physical issue #34](https://github.com/techrote/USBaudio-ESP32S3/issues/34) and the exact [physical handover](https://github.com/techrote/USBaudio-ESP32S3/blob/beb2ec2848fc8a38d6114e6a23272c74b08365f1/docs/tts/TTS-FOUNDRY-002-PHYSICAL-HANDOVER.md). Identify the board, verify recoverability and obtain explicit board-specific permission for flashing. HWLAB never flashes, resets, writes GPIO or guesses COM ports.
2. If Resetaboot is not physically commissioned, use owner-managed installation and verified ROM/flash receipts. [Resetaboot #1–#12](https://github.com/techrote/embedagent-toolkit/issues/1) owns board control; its USB-only diagnostic stage is insufficient to authorize actuation. Use the existing illustrated wiring/commissioning guides for that project.
3. Install `pyserial==3.5` in a dedicated local Python environment if needed. Build the **existing recorder** from [USBaudio-ESP32S3 PR #28 exact source](https://github.com/techrote/USBaudio-ESP32S3/tree/12741dfa614b7adc75fc99dfcdf9fa002698ad8e/tools/usb_audio_capture), using .NET 8 and `dotnet restore --locked-mode`, `dotnet build --no-restore -c Release`. Use an isolated worktree, not a floating main branch or a downloaded unknown executable. Run its `--self-check` and save the result. Do not merge or redistribute that project merely to build the tool.
4. Run `py -3.12 hwlab.py inventory` to enumerate present PnP/COM identities without opening serial. Privately list the existing recorder's active capture endpoints with `UsbAudioCapture.exe --list`. Identify the intended composite device, CDC interface and exact MMDevice capture ID. No default or friendly-name fallback is allowed. The live adapter also requires a common nonzero Windows ContainerId for USB root, CDC and audio endpoint. If Windows cannot establish that association, stop rather than weakening checks.
5. Create a private local binding outside Git. Use the intentionally invalid template below; replace all placeholders only after confirming the specific campaign, board and endpoint. This is a local owner attestation, not a cryptographic authorization service. Restrict access to the Windows user and keep the recorder directory read-only to other processes. The lease protects cooperative HWLAB processes, not arbitrary external programs or an unqualified boardctl installation. Do not run other flashing or capture tools concurrently.
6. Obtain the exact campaign hash from `validate`. Supply the original archive path, reviewed recorder deployment directory and **every file's** SHA-256 relative to that directory, including DLLs and metadata. No extra files are admitted. For example, on the owner's machine, generate the mapping with:
```powershell
$root = (Resolve-Path '<reviewed recorder build directory>').Path
$m = @{}
Get-ChildItem -LiteralPath $root -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Substring($root.Length+1).Replace('\','/')
  $m[$rel] = (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLower()
}
$m | ConvertTo-Json -Depth 4
```
Do not place the binding inside the recorder directory. Fill the expiry within 24 hours of the authorized session. Provide a recovery plan and actual owner-verified installation attestation. The tool checks expected engine via STATUS after opening CDC; it cannot independently prove installed image bytes from a USB product string.

## 4 — Execute and retain private evidence

```powershell
py -3.12 hwlab.py run campaigns/microvox.json --live --binding "$HOME\HWLAB-private\microvox-binding.json" --out "$HOME\HWLAB-private\attempts"
```

This opens the exact application CDC port (DTR intentionally asserted; it can affect a device), requires protocol-v2 ACK and matching completion IDs, captures only the bound UAC endpoint via the reviewed recorder in exclusive PCM16 stereo at 48 kHz, and measures original WAV content and target STATUS telemetry. It submits 17 corpus items, a cancellation and restart trial, invalid-command and range negatives, and a 30-minute capture with repeated speech requests. Each action revalidates local identity; the run stops after failures and retains raw private receipts. If endpoint startup is not proven, the recording/command time alignment is NOT_RUN. Do not infer continuity or precise latency from content metrics; the recorder's strict source-sequence oracle is not supported by these TTS firmware images. A physically recorded WAV is not an intelligibility assessment.

Manual-only gates: actual flash verification, concurrent queue-pressure/overlong input, physical CDC/USB reconnection, UAC alternate settings/suspend/resume, exact cancellation-to-silence timing and human listening. These require the #34 handover and separate authorized trials. The live Python/PowerShell/recorder route is a candidate, not yet tested on a real Windows endpoint. No automatic retry of failed commands, no boot/reset/flash fallback. When a run fails, check identity and recovery before restarting. Closing CDC terminates the firmware control session; it is not an independent hardware safety interlock.

Use `replay` for file hash/PCM metrics validation, `export` for shareable status. Receipt manifests detect ordinary corruption, not malicious rewriting of both receipt and evidence. Preserve original logs and archive digests; have an independent reviewer inspect the actual run. Never post raw device IDs, paths, logs, voice captures or private bindings to the public repository.

## 5 — Binding template (invalid until completed locally)

Use [binding.example.json](binding.example.json). Do not edit it in Git. The source/app hashes are filled by the exact selected campaign and must be changed if that campaign changes. The same binding cannot authorize the other engine.
