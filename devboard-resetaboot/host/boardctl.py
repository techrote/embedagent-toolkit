"""M1 USB-only commissioning client; no target actuation or flashing."""
import argparse
import json
import re
import secrets
import sys
import time

MAX_ID = 4294967295
MAX_REPLY = 2048
PROFILE = "c3-supermini-usb-only"


class ProtocolError(Exception):
    pass


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ProtocolError("duplicate JSON key")
        obj[key] = value
    return obj


def decode(raw):
    if not raw or len(raw) > MAX_REPLY or not raw.endswith(b"\n"):
        raise ProtocolError("missing, partial or oversized receipt")
    try:
        value = json.loads(raw.decode("ascii"), object_pairs_hook=_pairs)
    except (ValueError, UnicodeError) as exc:
        raise ProtocolError("malformed receipt") from exc
    if not isinstance(value, dict):
        raise ProtocolError("receipt must be an object")
    keys = {"v", "supervisor", "session", "build", "profile", "id", "channel", "result",
            "terminal", "evidence", "high_water", "enabled_mask", "active_id",
            "gpio_control", "reset_asserted", "boot_asserted"}
    if set(value) != keys:
        raise ProtocolError("unexpected receipt schema")
    for key, pattern in (("supervisor", r"[0-9a-f]{12}"), ("session", r"[0-9a-f]{16}"),
                         ("build", r"[0-9a-f]{64}")):
        if not isinstance(value.get(key), str) or not re.fullmatch(pattern, value[key]):
            raise ProtocolError("invalid " + key)
    for key, low, high in (("v", 1, 1), ("id", 0, MAX_ID), ("channel", 0, 8),
                           ("high_water", 0, MAX_ID), ("enabled_mask", 0, 0), ("active_id", 0, 0)):
        n = value.get(key)
        if type(n) is not int or not low <= n <= high:
            raise ProtocolError("invalid " + key)
    for key, expected in (("terminal", True), ("gpio_control", False),
                          ("reset_asserted", False), ("boot_asserted", False)):
        if value.get(key) is not expected:
            raise ProtocolError("unexpected " + key)
    if value.get("profile") != PROFILE or value.get("evidence") != "NONE":
        raise ProtocolError("unexpected diagnostic profile or evidence")
    if value.get("result") != "OK":
        raise ProtocolError("device refused request: " + str(value.get("result")))
    return value


class Client:
    """One explicitly selected serial connection; no automatic retry or port probing."""
    def __init__(self, port, expected=None, timeout=3.0, expected_build=None):
        self.port = port
        self.expected = expected
        self.expected_build = expected_build
        self.timeout = timeout
        self.hello = None

    def exchange(self, request_id, verb, channel=0):
        # Strict allowlist: M1 host cannot send physical control or RELEASE.
        if verb not in {"HELLO", "PING", "LIST", "STATUS"}:
            raise ProtocolError("operation unavailable in USB-only diagnostic")
        if (type(request_id) is not int or not 1 <= request_id <= MAX_ID or
                type(channel) is not int or (not 1 <= channel <= 8 if verb == "STATUS" else channel != 0)):
            raise ProtocolError("invalid request shape")
        msg = f"{request_id} {verb}" + (f" {channel}" if channel else "") + "\n"
        data = msg.encode("ascii")
        if self.port.write(data) != len(data):
            raise ProtocolError("partial serial write; do not retry automatically")
        deadline = time.monotonic() + self.timeout
        reply = bytearray()
        while time.monotonic() < deadline and len(reply) <= MAX_REPLY:
            block = self.port.read(1)
            if not block:
                continue
            reply.extend(block)
            if block == b"\n":
                break
        receipt = decode(bytes(reply))
        if receipt["id"] != request_id or receipt["channel"] != channel:
            raise ProtocolError("receipt request mismatch")
        if verb != "HELLO" and receipt["high_water"] != request_id:
            raise ProtocolError("unexpected high-water")
        if self.expected is not None and receipt["supervisor"] != self.expected:
            raise ProtocolError("supervisor identity mismatch")
        if self.expected_build is not None and receipt["build"] != self.expected_build:
            raise ProtocolError("firmware build mismatch")
        if self.hello is not None and any(receipt[key] != self.hello[key]
                                          for key in ("supervisor", "session", "build", "profile")):
            raise ProtocolError("device identity/session changed; stop and rediscover")
        return receipt

    def run(self, operation, channel=0):
        if operation not in {"probe", "ping", "list", "status"}:
            raise ProtocolError("operation unavailable in USB-only diagnostic")
        if operation != "probe" and self.expected is None:
            raise ProtocolError("expected supervisor identity required")
        self.hello = None
        # HELLO is replay-exempt; unpredictable correlation ID rejects stale buffered HELLO.
        self.hello = self.exchange(secrets.randbelow(MAX_ID) + 1, "HELLO")
        if operation == "probe":
            return self.hello
        next_id = self.hello["high_water"] + 1
        if next_id > MAX_ID:
            raise ProtocolError("request ID exhausted; authorized restart required")
        return self.exchange(next_id, operation.upper(), channel)


def port_records():
    from serial.tools import list_ports
    return [{"port": p.device, "vid": p.vid, "pid": p.pid, "serial": p.serial_number,
             "location": p.location, "description": p.description} for p in list_ports.comports()]


def open_explicit(port):
    import serial
    # Set control-line state before open; OS/driver may still toggle lines.
    kwargs = {"port": None, "baudrate": 115200, "timeout": 0.05, "write_timeout": 1}
    if sys.platform.startswith("linux"):
        kwargs["exclusive"] = True
    connection = serial.Serial(**kwargs)
    connection.dtr = False
    connection.rts = False
    connection.port = port
    try:
        connection.open()
    except Exception:
        connection.close()
        raise
    return connection


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="operation", required=True)
    for name in ("doctor", "discover"):
        sp = sub.add_parser(name)
        sp.add_argument("--json", action="store_true", help="JSON output (default)")
    for name in ("probe", "ping", "list", "status"):
        sp = sub.add_parser(name)
        sp.add_argument("--port", required=True, help="explicitly verified supervisor port")
        sp.add_argument("--expect-id", required=name != "probe")
        sp.add_argument("--expect-build", help="expected 64 lowercase hex ELF SHA-256 from verified manifest")
        sp.add_argument("--json", action="store_true", help="JSON output (default)")
        if name == "status":
            sp.add_argument("channel", type=int, choices=range(1, 9))
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.operation in {"doctor", "discover"}:
            records = port_records()
            result = {"mode": "USB_DIAGNOSTIC_ONLY", "ports": records, "gpio_control": False}
        else:
            expected = args.expect_id
            if expected is not None and not re.fullmatch(r"[0-9a-f]{12}", expected):
                raise ProtocolError("--expect-id must be the 12 lowercase hex characters from HELLO")
            if args.expect_build is not None and not re.fullmatch(r"[0-9a-f]{64}", args.expect_build):
                raise ProtocolError("--expect-build must be the 64 lowercase hex ELF hash")
            with open_explicit(args.port) as connection:
                result = Client(connection, expected, expected_build=args.expect_build).run(args.operation, getattr(args, "channel", 0))
        print(json.dumps(result, indent=2))
        return 0
    except (ProtocolError, OSError, ImportError, ValueError) as exc:
        print(json.dumps({"error": str(exc), "status": "STOP", "gpio_control": False}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
