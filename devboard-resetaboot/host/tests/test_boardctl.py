import json
import unittest
from unittest.mock import patch
from boardctl import Client, ProtocolError, decode, parser

ID = "abcdef012345"
SESSION = "0123456789abcdef"
def receipt(i=1, channel=0, high=0, **overrides):
    value = dict(v=1, supervisor=ID, session=SESSION, build="a"*64, profile="c3-supermini-usb-only",
                 id=i, channel=channel, result="OK", terminal=True, evidence="NONE",
                 high_water=high, enabled_mask=0, active_id=0, gpio_control=False,
                 reset_asserted=False, boot_asserted=False)
    value.update(overrides)
    return json.dumps(value).encode("ascii")+b"\n"

class Fake:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.pending = bytearray()
        self.writes = []
    def write(self, data):
        self.writes.append(data)
        self.pending.extend(next(self.responses))
        return len(data)
    def read(self, n):
        result = bytes(self.pending[:n])
        del self.pending[:n]
        return result

class Tests(unittest.TestCase):
    def setUp(self):
        mock = patch('boardctl.secrets.randbelow', return_value=0)
        mock.start()
        self.addCleanup(mock.stop)

    def test_random_hello_rejects_stale(self):
        p = Fake([receipt()])
        with patch('boardctl.secrets.randbelow', return_value=41):
            with self.assertRaises(ProtocolError): Client(p).run('probe')
        self.assertEqual(p.writes, [b'42 HELLO\n'])

    def test_expected_build_mismatch(self):
        p = Fake([receipt()])
        with self.assertRaises(ProtocolError): Client(p, ID, expected_build='b'*64).run('ping')
        self.assertEqual(len(p.writes), 1)

    def test_unknown_fields_refused(self):
        with self.assertRaises(ProtocolError): decode(receipt(unknown=True))

    def test_probe_only(self):
        p = Fake([receipt()])
        self.assertEqual(Client(p).run("probe")["supervisor"], ID)
        self.assertEqual(p.writes, [b"1 HELLO\n"])
    def test_reconnect_and_status(self):
        p = Fake([receipt(high=17), receipt(18, 2, 18)])
        self.assertEqual(Client(p, ID).run("status", 2)["channel"], 2)
        self.assertEqual(p.writes, [b"1 HELLO\n", b"18 STATUS 2\n"])
    def test_identity_mismatch(self):
        p = Fake([receipt(supervisor="000000000001")])
        with self.assertRaises(ProtocolError): Client(p, ID).run("ping")
        self.assertEqual(len(p.writes),1)
    def test_session_change(self):
        p = Fake([receipt(), receipt(1,high=1,session="0"*16)])
        with self.assertRaises(ProtocolError): Client(p, ID).run("ping")
    def test_id_mismatch(self):
        p = Fake([receipt(),receipt(2,high=2)])
        with self.assertRaises(ProtocolError): Client(p,ID).run("ping")
    def test_missing_expected(self):
        p=Fake([])
        with self.assertRaises(ProtocolError): Client(p).run("ping")
        self.assertFalse(p.writes)
    def test_exhaustion(self):
        p=Fake([receipt(high=4294967295)])
        with self.assertRaises(ProtocolError): Client(p,ID).run("list")
        self.assertEqual(len(p.writes),1)
    def test_actuation_not_available(self):
        p=Fake([])
        with self.assertRaises(ProtocolError): Client(p,ID).exchange(1,"BOOT",1)
        self.assertFalse(p.writes)
        with self.assertRaises(SystemExit): parser().parse_args(["reset","1"])
    def test_bad_receipts(self):
        for raw in (b"", b"not json\n", b"{}\n", receipt()[:-1], b"x"*2049,
                    receipt(gpio_control=True),receipt(enabled_mask=1),receipt(v=True),
                    receipt(terminal=False),receipt(evidence="COMMAND_ACK"),receipt(result="DISABLED"),
                    receipt(active_id=1), receipt(reset_asserted=True),
                    receipt().replace(b'"v": 1',b'"v": 1, "v": 1')):
            with self.subTest(raw=raw[:80]), self.assertRaises(ProtocolError): decode(raw)
    def test_partial_timeout_no_retry(self):
        p=Fake([b"{"])
        with self.assertRaises(ProtocolError): Client(p,ID,timeout=0.002).run("ping")
        self.assertEqual(len(p.writes),1)

if __name__ == "__main__":
    unittest.main()
