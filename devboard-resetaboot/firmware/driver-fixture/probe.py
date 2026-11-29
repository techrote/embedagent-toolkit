"""Explicit single disconnected-driver diagnostic; never a target control client."""
import argparse
import json
import re
import sys
import serial

PROFILE = "c3-supermini-driver-fixture"
MAX_LINE = 640


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def receive(port):
    raw = port.read_until(b"\n", MAX_LINE)
    require(raw.endswith(b"\n") and len(raw) < MAX_LINE, "missing/partial/oversize receipt")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    result = json.loads(raw.decode("ascii"), object_pairs_hook=unique)
    require(isinstance(result, dict), "not an object")
    return result


def write(port, message):
    data = message.encode("ascii")
    require(port.write(data) == len(data), "partial request write")


def validate(r, expected_id, build, session=None):
    require(type(r.get("v")) is int and r["v"] == 2 and r.get("profile") == PROFILE,
            "wrong protocol or profile")
    require(r.get("supervisor") == expected_id and r.get("build") == build, "identity/build mismatch")
    require(isinstance(r.get("session"), str) and re.fullmatch("[0-9a-f]{16}", r["session"]),
            "invalid boot session")
    require(session is None or session == r["session"], "boot session changed")
    require(r.get("gpio_control") is True and type(r.get("enabled_mask")) is int
            and r["enabled_mask"] == 1 and r.get("target_authorized") is False, "capability mismatch")
    for key in ("id", "channel", "high_water", "active_id"):
        require(type(r.get(key)) is int and 0 <= r[key] <= 4294967295, "invalid integer: "+key)
    for key in ("terminal", "reset_asserted", "boot_asserted"):
        require(type(r.get(key)) is bool, "invalid boolean: "+key)


def run(port, expected_id, build, operation):
    write(port, "\nRAB2 - 1 HELLO\n")
    hello = receive(port)
    validate(hello, expected_id, build)
    require(hello["id"] == 1 and hello["channel"] == 0 and hello.get("result") == "OK"
            and hello["terminal"] and hello.get("evidence") == "NONE"
            and hello["active_id"] == 0 and not hello["reset_asserted"]
            and not hello["boot_asserted"], "not idle or unexpected HELLO")
    ticket = hello.get("ticket")
    require(isinstance(ticket, str) and re.fullmatch("[0-9a-f]{16}", ticket), "missing freshness ticket")
    # Do not print ticket; retain receipt identity locally.
    print(json.dumps({k:v for k,v in hello.items() if k != "ticket"}))
    if operation == "probe":
        return
    require(operation in ("pulse-en", "pulse-boot"), "unsupported operation")
    req = hello["high_water"] + 1
    require(req <= 4294967295, "request ID exhausted")
    verb = "PULSE_EN" if operation == "pulse-en" else "PULSE_BOOT"
    write(port, f"RAB2 {ticket} {req} {verb} 1\n")
    started = receive(port)
    validate(started, expected_id, build, hello["session"])
    require(started["id"] == req and started["channel"] == 1 and started["active_id"] == req
            and started["high_water"] == req and started.get("result") == "STARTED"
            and not started["terminal"] and started.get("evidence") == "NONE"
            and started["reset_asserted"] == (operation == "pulse-en")
            and started["boot_asserted"] == (operation == "pulse-boot"), "ambiguous STARTED")
    terminal = receive(port)
    validate(terminal, expected_id, build, hello["session"])
    require(terminal["id"] == req and terminal["channel"] == 1 and terminal["high_water"] == req
            and terminal["active_id"] == 0 and terminal.get("result") == "COMPLETE"
            and terminal["terminal"] and terminal.get("evidence") == "COMMAND_ACK"
            and not terminal["reset_asserted"] and not terminal["boot_asserted"], "ambiguous/failed terminal")
    print(json.dumps(started))
    print(json.dumps(terminal))
    print("COMMAND_ACK only; measure both drains independently.", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", required=True)
    p.add_argument("--expect-id", required=True)
    p.add_argument("--expect-build", required=True)
    p.add_argument("--operation", choices=("probe", "pulse-en", "pulse-boot"), default="probe")
    p.add_argument("--confirm-driver-only", action="store_true")
    args = p.parse_args()
    if not re.fullmatch("[0-9a-f]{12}", args.expect_id) or not re.fullmatch("[0-9a-f]{64}", args.expect_build):
        p.error("exact lowercase factory ID and ELF build hash required")
    if args.operation != "probe" and not args.confirm_driver_only:
        p.error("owner-confirmed disconnected-target fixture and armed scope required")
    try:
        port = serial.Serial(port=None, baudrate=115200, timeout=1.5, write_timeout=0.5)
        port.dtr = False
        port.rts = False
        port.port = args.port
        with port:
            run(port, args.expect_id, args.expect_build, args.operation)
    except (OSError, ValueError, RuntimeError, serial.SerialException) as exc:
        print(f"STOP: {exc}; inspect actual lines; no automatic retry.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
