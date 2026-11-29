# SuperMini commissioning stage 0 — USB only

**Draft diagnostic kit; no GPIO or target wiring.** First qualify the host/USB path with one C3 SuperMini, unplug all other boards and leave all GPIOs unconnected. This is not the reset/boot release.

Two boards are sufficient: label the first SUPERVISOR and the second TARGET. Use only the supervisor for this stage. USB Serial/JTAG (not an external CH340/CP210x bridge) is the typical SuperMini transport. Exact clones differ; confirm silk markings, chip and flash size. See [Apache NuttX SuperMini reference](https://nuttx.apache.org/docs/latest/platforms/risc-v/esp32c3/boards/esp32c3-supermini/index.html). GPIO0/1 are candidate future RESET/BOOT gate outputs only; they are **not configured by this image**. GPIO9 is the target's BOOT strap; target EN normally needs an identified RESET switch pad. Do not solder or connect target yet.

## 1. Obtain the software

Use only the exact-source successful build from the draft PR's Actions run, after checking the manifest and board identity, or build with ESP-IDF v5.4.2. Do not flash any other board. Flashing this image overwrites existing firmware on the selected supervisor; use a spare whose contents you are willing to replace. Preserve existing firmware if valuable. Build instructions from an ESP-IDF v5.4.2 shell:

```powershell
cd devboard-resetaboot/firmware/usb-diagnostic
idf.py set-target esp32c3
idf.py build
```

The firmware is configured for 4 MB flash; check your actual chip/flash. No eFuse modification, no erase-all, no arbitrary offsets. Record the exact source SHA, build, image and flash command.

## 2. Set up the host client

In Windows PowerShell, from repository root:
```powershell
py -3 -m venv .venv-resetaboot
.\.venv-resetaboot\Scripts\python.exe -m pip install ./devboard-resetaboot/host
.\.venv-resetaboot\Scripts\boardctl.exe discover --json
```
Linux equivalent: create a Python 3.10+ venv and install the same host directory. Use the venv's boardctl. Do not elevate or disable security policies unnecessarily. Discovery enumerates only; it never opens or sends bytes to any port. Output contains USB serial numbers: retain privately.

## 3. Identify and provision the supervisor

Unplug/replug only the supervisor to identify its actual COM/tty port in discovery / Device Manager. Verify the correct chip and flash before writing; follow the pinned ESP-IDF/esptool instructions. From the diagnostic project, with actual port substituted and other boards unplugged:
```powershell
idf.py -p COM12 flash
```
This is a supervisor-only explicit user action. If ROM download requires manual intervention, hold BOOT, tap RESET, release BOOT, identify the re-enumerated port and retry only after checking identity. After flash allow re-enumeration and normal boot. Do not assume port number persists. Avoid keeping IDF monitor open simultaneously.

## 4. Probe with no wiring

Substitute the actual confirmed supervisor COM port:
```powershell
.\.venv-resetaboot\Scripts\boardctl.exe probe --port COM12 --json
.\.venv-resetaboot\Scripts\boardctl.exe ping --port COM12 --expect-id <12-lowercase-hex-from-probe>
.\.venv-resetaboot\Scripts\boardctl.exe list --port COM12 --expect-id <same-id>
.\.venv-resetaboot\Scripts\boardctl.exe status 1 --port COM12 --expect-id <same-id>
```
Run from repository root; angle-bracket placeholders must be replaced, not typed literally. These commands are read-only. Opening serial can still have driver-level DTR/RTS side effects; use only the explicitly identified spare supervisor. Expected receipt: v=1, profile=c3-supermini-usb-only, terminal=true, result=OK, gpio_control=false, enabled_mask=0, active_id=0, evidence=NONE and reset_asserted/boot_asserted=false. Build and per-boot session IDs must be present. After normal supervisor reboot, rediscover and verify stable supervisor ID but new session ID. The session nonce is a reboot discriminator, not authentication.

No reset/boot/flash commands exist in this CLI. Firmware rejects RESET/BOOT for every channel and never configures GPIOs. A successful probe is USB/protocol evidence only, not physical GPIO or target acceptance. If boot logs corrupt a receipt, connection times out or identity differs, stop, inspect the port/firmware and rediscover; no automatic retries. Save sanitized receipts and logs locally. Next stage: reviewed external drivers, separately built driver-only pulse fixture, physical measurement and explicit commissioning. 
