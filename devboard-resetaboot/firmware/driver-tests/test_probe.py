import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent/"driver-fixture"))
import probe

ID = "0123456789ab"
BUILD = "a"*64
SESSION = "b"*16
TICKET = "c"*16

def response(**overrides):
    data = dict(v=2, supervisor=ID, build=BUILD, session=SESSION, profile=probe.PROFILE,
                ticket=TICKET, id=1, channel=0, active_id=0, high_water=0, enabled_mask=1,
                gpio_control=True, target_authorized=False, result="OK", terminal=True,
                evidence="NONE", reset_asserted=False, boot_asserted=False)
    data.update(overrides)
    return (json.dumps(data)+"\n").encode()

class Port:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.writes = []
    def write(self, data):
        self.writes.append(data)
        return len(data)
    def read_until(self, delimiter, limit):
        return next(self.responses, b"")

class ProbeTests(unittest.TestCase):
    def run_probe(self, port, operation):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            probe.run(port, ID, BUILD, operation)

    def test_probe_never_pulses(self):
        port = Port(response())
        self.run_probe(port, "probe")
        self.assertEqual(port.writes, [b"\nRAB2 - 1 HELLO\n"])

    def test_pulse_one_request(self):
        port = Port(response(high_water=4),
                    response(id=5, channel=1, active_id=5, high_water=5, ticket="",
                             terminal=False, result="STARTED", reset_asserted=True),
                    response(id=5, channel=1, high_water=5, ticket="", result="COMPLETE", evidence="COMMAND_ACK"))
        self.run_probe(port, "pulse-en")
        self.assertEqual(port.writes[1], f"RAB2 {TICKET} 5 PULSE_EN 1\n".encode())
        self.assertEqual(len(port.writes), 2)

    def test_identity_profile_mismatch_no_pulse(self):
        for kwargs in (dict(profile="c3-supermini-usb-only"), dict(build="d"*64),
                       dict(supervisor="e"*12), dict(target_authorized=True),
                       dict(active_id=1), dict(reset_asserted=True)):
            with self.subTest(kwargs=kwargs):
                port = Port(response(**kwargs))
                with self.assertRaises(RuntimeError):
                    self.run_probe(port, "pulse-boot")
                self.assertEqual(len(port.writes), 1)

    def test_ambiguous_no_retry(self):
        for final in (b"", b'{"v":2', response(id=1, channel=1, high_water=1, result="COMPLETE",
                                                  evidence="COMMAND_ACK", session="d"*16)):
            port = Port(response(), response(id=1, channel=1, active_id=1, high_water=1, ticket="",
                                            terminal=False, result="STARTED", boot_asserted=True), final)
            with self.assertRaises(RuntimeError):
                self.run_probe(port, "pulse-boot")
            self.assertEqual(len(port.writes), 2)

    def test_duplicate_json_keys(self):
        port = Port(b'{"v":2,"v":1}\n')
        with self.assertRaises(RuntimeError):
            self.run_probe(port, "probe")
        self.assertEqual(len(port.writes), 1)

if __name__ == "__main__":
    unittest.main()
