# SuperMini commissioning stage 0 — USB only

**Draft/HOLD. Use only a kit whose complete exact-source workflow succeeded, including both extracted-package jobs and the portable core workflow. Physical evidence is NOT_RUN/HUMAN_REQUIRED until the local evaluator is executed.**

One board only, labelled SUPERVISOR. Unplug the second SuperMini and all other devboards; all supervisor GPIOs remain unconnected. Confirm the board is a spare ESP32-C3 SuperMini with 4 MB flash. Flashing overwrites its existing application; preserve valuable contents first. No GPIO, target, reset/boot actuation, erase-all, fuse writes or automatic target selection are authorized. The supervisor's manual BOOT/RESET buttons are used only for its own provisioning. Exact clones differ; see the [SuperMini reference](https://nuttx.apache.org/docs/latest/platforms/risc-v/esp32c3/boards/esp32c3-supermini/index.html).

## 1. Verify and install the Windows kit

Download the Actions artifact from the successful exact-head PR #21 run (GitHub sign-in may be necessary). Extract the outer artifact containing resetaboot-usb-kit.zip and its .sha256 sidecar. Compare the inner archive hash with the published run's package job output and the sidecar before extracting. PowerShell in the outer extraction directory, using Python 3.12 x64:

    $ErrorActionPreference = 'Stop'
    $actual = (Get-FileHash .\resetaboot-usb-kit.zip -Algorithm SHA256).Hash.ToLower()
    $expected = ((Get-Content .\resetaboot-usb-kit.zip.sha256) -split ' ')[0]
    if ($actual -ne $expected) { throw 'Archive hash mismatch' }
    Expand-Archive .\resetaboot-usb-kit.zip -DestinationPath '.\Resetaboot USB Kit'
    Set-Location '.\Resetaboot USB Kit'
    py -3.12 usb_kit.py verify .
    if ($LASTEXITCODE) { throw 'Package verification failed' }
    $manifest = Get-Content .\manifest.json -Raw | ConvertFrom-Json
    $manifest | Select-Object source_sha,source_tree,workflow_event_sha,profile,hello_build,app_sha256
    py -3.12 -m venv "$env:LOCALAPPDATA\Resetaboot USB venv"
    if ($LASTEXITCODE) { throw 'venv failed' }
    $py = Join-Path $env:LOCALAPPDATA 'Resetaboot USB venv\Scripts\python.exe'
    & $py -m pip install --no-index --find-links wheels --only-binary=:all: resetaboot-boardctl==0.1.0 -r usb-windows-requirements.txt
    if ($LASTEXITCODE) { throw 'Install failed' }
    & $py -m esptool version
    if ($LASTEXITCODE) { throw 'esptool unavailable' }

Compare manifest source SHA with the qualified PR application SHA (not the merge ref); compare hello_build with the printed ELF hash. The package verifies the actual app descriptor against the included ELF SHA-256, not the app binary hash. SHA256SUMS covers the staged files, docs, source, evaluator and wheels. The inner archive SHA and GitHub outer artifact digest are distinct. Python 3.12 x64 is the only supported offline Windows flashing environment for this kit. No full IDF, administrator install or machine-wide policy change required. Do not modify the extracted kit; the venv and local receipts must be outside it.

## 2. Positively identify the supervisor, then obtain owner authorization

    & $py -m boardctl discover --json

Discovery only enumerates ports. Unplug/replug the supervisor and compare enumeration/Device Manager; do not auto-select. Keep all device identities private. With explicit owner approval to overwrite this one board, manually enter its ROM mode (hold its BOOT, tap RESET, release BOOT); rediscover the actual ROM COM port. Assign the confirmed port, replacing the example:

    $Port = 'COM12'
    & $py -m esptool --chip esp32c3 --port $Port --before no_reset --after no_reset flash_id
    if ($LASTEXITCODE) { throw 'ROM probe failed; stop' }

Confirm ESP32-C3 and detected 4 MB flash. If the board/port/chip/flash size is uncertain, stop. Confirm that the exact verified kit and flash configuration match the board and get explicit permission for the write. No automatic retry, fallback or arbitrary offset. This probe is not permission to flash.

## 3. Flash the verified firmware, only after explicit authorization

From the kit root:

    Push-Location firmware
    try {
      & $py -m esptool --chip esp32c3 --port $Port --before no_reset --after no_reset write_flash '@flash_args'
      if ($LASTEXITCODE) { throw 'Flash failed; stop, do not retry blindly' }
    } finally { Pop-Location }

The generated flash_args and flasher_args.json are verified against the actual images and flash extents by usb_kit.py. Never substitute offsets or force options. After successful flash verification, manually reset the supervisor normally (BOOT released); allow native USB to re-enumerate, rediscover and reconfirm its application COM port.

## 4. Read-only application evaluation

Set the confirmed application port, then run:

    $Port = 'COM12'
    & $py -m boardctl probe --port $Port --expect-build $manifest.hello_build --json
    if ($LASTEXITCODE) { throw 'Probe failed; stop' }

Privately compare its factory supervisor identifier to the observed board; use that exact 12-hex identifier in the next commands. The evaluator requires explicit identity and build provenance, probes only this port, never flashes, sends only the read-only allowlist and stops on any error or identity/session change. Save receipt outside the kit.

    $Supervisor = 'replace-with-observed-12-lowercase-hex-id'
    & $py evaluate_usb.py --port $Port --expect-id $Supervisor --output "$env:LOCALAPPDATA\resetaboot-usb-receipts.json"
    if ($LASTEXITCODE) { throw 'USB evaluation failed; stop' }

Expect USB_PROTOCOL_PASS only if probe, ping, list, status 1 and status 8 return matching build, identity, boot discriminator, valid terminal receipts, zero enabled mask, zero active ID, false assertions and gpio_control=false. This is USB/protocol evidence only. For a separate reboot witness, manually reboot the isolated supervisor, rediscover, repeat the evaluator with a new output file and compare stable supervisor/build and changed session. No GPIO or target evidence is implied. Keep receipts private; report only sanitized results. USB opening may cause OS/driver DTR/RTS effects; stop on unexpected reboot or partial receipt. The random HELLO correlation ID mitigates stale buffered replies, not authentication. Partial input idle for a second is discarded through LF; if the first new exchange fails, stop, rediscover and inspect manually. Native USB disconnect/reconnect timing remains a physical witness. Do not send raw control commands to the board for commissioning.

## Optional source build

Separate from the prebuilt kit, checkout the exact qualified application SHA and use ESP-IDF v5.4.2:

    cd devboard-resetaboot/firmware/usb-diagnostic
    idf.py set-target esp32c3
    idf.py build

A local rebuild has its own ELF/build identity; it is not the frozen CI artifact. On Linux the extracted host wheel and pyserial install offline; the Windows flash wheelhouse is not qualified for Linux flashing. No live USB access in hosted CI. No wiring or driver-only qualification is included.
