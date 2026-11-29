import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOST))
import boardtxn as tx
import boardtxn_policy as policy
from boardtxn_lease import Busy, Lease, LeaseExpired, target_keys

class Fault(tx.Mock):
    def __init__(self, target, project, stage, transform):
        super().__init__(target, project)
        self.stage, self.transform = stage, transform

    def execute(self, stage, request_id, deadline):
        r = super().execute(stage, request_id, deadline)
        return self.transform(r) if stage == self.stage else r

def replace(key, value):
    def change(row):
        row[key] = value
        return row
    return change

def payload(key, value):
    def change(row):
        row["data"][key] = value
        return row
    return change

class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.artifacts = self.root / "images"
        self.r, self.m = tx.fixture(self.artifacts)
        self.t = self.r["targets"]["mock-c3"]
        self.p = self.m["project"]

    def run_tx(self, adapter=None, clock=None):
        kw = {"clock": clock} if clock else {}
        return tx.execute(self.r, self.m, self.artifacts, self.root / "state", adapter, **kw)

    def test_complete_mock_and_churn(self):
        adapter = tx.Mock(self.t, self.p)
        path, r = self.run_tx(adapter)
        self.assertEqual(r["exit_code"], tx.OK)
        self.assertEqual(r["physical_acceptance"], "NOT_RUN")
        self.assertEqual(adapter.calls, list(policy.STAGES))
        self.assertTrue(adapter.closed)
        self.assertFalse(adapter.monitor_open)
        self.assertTrue(all(s["evidence"] == "MOCK" and s["outcome"] == "PASS" for s in r["stages"]))
        self.assertEqual([r["stages"][i]["receipt"]["data"]["port"] for i in (1, 5, 9)],
                         ["COM902", "COM903", "COM904"])
        self.assertEqual(json.loads((path / "receipt.json").read_text()), r)
        self.assertEqual(list((self.root/"state"/"recovery").iterdir()), [])
        self.assertEqual(self.run_tx()[1]["exit_code"], tx.OK)

    def test_dry_run_plan(self):
        p = policy.plan(self.r, self.m, self.artifacts)
        self.assertEqual(p["mode"], "MOCK")
        self.assertEqual(p["flash_plan"]["mode"], "PLAN_ONLY")
        self.assertEqual(p["flash_plan"]["version"], "4.9.0")
        for k in ("rom", "flash_metadata", "write", "verify"):
            a = p["flash_plan"][k]
            self.assertEqual(a[a.index("--before")+1], "no_reset")
            self.assertEqual(a[a.index("--after")+1], "no_reset")
            self.assertNotIn("--force", a)
            self.assertNotIn("erase_flash", a)
        self.assertFalse((self.root / "state").exists())

    def test_platformio_plan(self):
        self.p["adapter"] = "platformio"
        self.t["projects"][0]["adapter"] = "platformio"
        self.assertEqual(policy.plan(self.r, self.m, self.artifacts)["build_argv"], ["pio", "run"])

    def test_refusals_pre_adapter(self):
        cases = [
            ("unknown", lambda r,m,t,p: m.update(target="other")),
            ("live", lambda r,m,t,p: m.update(mode="LIVE")),
            ("uncommissioned", lambda r,m,t,p: t.update(commissioned=False)),
            ("unreviewed", lambda r,m,t,p: t.update(owner_reviewed=False)),
            ("disabled", lambda r,m,t,p: t["supervisor"].update(gpio_control=False)),
            ("usb-only", lambda r,m,t,p: t["supervisor"].update(profile="c3-supermini-usb-only")),
            ("self-target", lambda r,m,t,p: t["supervisor"].update(identity=copy.deepcopy(t["app"]))),
            ("topology churn", lambda r,m,t,p: t["rom"].update(topology="other-hub")),
            ("missing proof", lambda r,m,t,p: t["app"].update(device_key="")),
            ("duplicate alias", lambda r,m,t,p: r["targets"].update(other=copy.deepcopy(t))),
            ("forbidden operation", lambda r,m,t,p: m["operations"].append("erase_flash")),
            ("arbitrary shell", lambda r,m,t,p: p.update(adapter="cmd /c anything")),
            ("wrong chip", lambda r,m,t,p: p.update(chip="esp32s3")),
            ("wrong source", lambda r,m,t,p: p.update(source="c"*40)),
            ("wrong version", lambda r,m,t,p: m.update(esptool="latest")),
            ("wrong offset", lambda r,m,t,p: p["images"][2].update(offset=0x11000)),
            ("overlap", lambda r,m,t,p: p["images"][2].update(offset=0x8000)),
            ("hash mismatch", lambda r,m,t,p: p["images"][0].update(sha256="f"*64)),
            ("unsafe path", lambda r,m,t,p: p["images"][0].update(name="../boot.bin")),
            ("bad deadline", lambda r,m,t,p: m.update(deadline_s=True)),
            ("unknown field", lambda r,m,t,p: m.update(shell="anything")),
        ]
        for name, change in cases:
            with self.subTest(name=name):
                r,m = copy.deepcopy(self.r),copy.deepcopy(self.m)
                t,p = r["targets"]["mock-c3"],m["project"]
                adapter = tx.Mock(t,p)
                change(r,m,t,p)
                with self.assertRaises(policy.Refused):
                    tx.execute(r,m,self.artifacts,self.root/"state",adapter)
                self.assertEqual(adapter.calls, [])

    def test_image_bytes_mismatch(self):
        (self.artifacts / "boot.bin").write_bytes(b"not the approved image")
        with self.assertRaises(policy.Refused):
            self.run_tx()

    def test_invalid_receipt_before_boot(self):
        cases = [
            ("identify-supervisor", payload("matches", 2)),
            ("identify-app", payload("port", "COM901")),
            ("identify-app", payload("identity", self.t["rom"])),
            ("build", payload("source", "c"*40)),
            ("close-monitor", payload("monitor_closed", False)),
            ("identify-app", replace("mode", "PHYSICAL")),
            ("identify-app", replace("request_id", 99)),
            ("identify-app", replace("session", "new-session")),
            ("identify-app", replace("terminal", False)),
        ]
        for stage, transform in cases:
            with self.subTest(stage=stage):
                a = Fault(self.t,self.p,stage,transform)
                _, r = self.run_tx(a)
                self.assertEqual(r["exit_code"],tx.FAILED)
                self.assertNotIn("boot",a.calls)
                self.assertTrue(a.closed)

    def test_ambiguous_boot_never_retries_and_blocks_restart(self):
        a = Fault(self.t,self.p,"boot",replace("terminal",False))
        _, r = self.run_tx(a)
        self.assertEqual(r["exit_code"],tx.RECOVERY)
        self.assertEqual(a.calls.count("boot"),1)
        self.assertNotIn("flash",a.calls)
        self.assertTrue(a.closed)
        b = tx.Mock(self.t,self.p)
        _, r = self.run_tx(b)
        self.assertEqual(r["exit_code"],tx.RECOVERY)
        self.assertEqual(b.calls,[])

    def test_rom_and_flash_fail_closed(self):
        cases = [
            ("identify-rom", payload("chip","esp32s3")),
            ("identify-rom", payload("flash_size",2097152)),
            ("identify-rom", payload("matches",2)),
            ("identify-rom", payload("rom_sync",False)),
            ("identify-rom", payload("security_changes",True)),
            ("flash", replace("terminal",False)),
            ("flash", payload("monitor_closed",False)),
            ("verify", payload("verified",False)),
            ("reset", replace("session","rebooted")),
            ("identify-application", payload("identity",self.t["rom"])),
            ("diagnose", payload("witness","mere USB enumeration")),
        ]
        for index,(stage, transform) in enumerate(cases):
            with self.subTest(stage=stage,index=index):
                a=Fault(self.t,self.p,stage,transform)
                _,r=tx.execute(self.r,self.m,self.artifacts,self.root/str(index),a)
                self.assertEqual(r["exit_code"],tx.RECOVERY)
                self.assertEqual(a.calls[-1],stage)
                self.assertEqual(a.calls.count(stage),1)
                self.assertTrue(a.closed)
                self.assertEqual(r["physical_acceptance"],"NOT_RUN")

    def test_timeout_and_cancellation(self):
        for stage, expected in (("build",tx.FAILED),("flash",tx.RECOVERY)):
            a=tx.Mock(self.t,self.p,stage)
            _,r=tx.execute(self.r,self.m,self.artifacts,self.root/stage,a)
            self.assertEqual(r["exit_code"],expected)
            self.assertTrue(a.closed)
        def interrupt(_):
            raise KeyboardInterrupt
        a=Fault(self.t,self.p,"identify-app",interrupt)
        _,r=self.run_tx(a)
        self.assertEqual(r["exit_code"],tx.CANCELLED)
        self.assertTrue(a.closed)

    def test_deadline_overrun(self):
        now=[0]
        def delay(row):
            now[0]+=4
            return row
        a=Fault(self.t,self.p,"identify-supervisor",delay)
        _,r=self.run_tx(a,lambda:now[0])
        self.assertEqual(r["exit_code"],tx.FAILED)
        self.assertEqual(a.calls,["identify-supervisor"])

    def test_lease_expiry_keeps_lock_until_close(self):
        now=[0]
        locks=self.root/"locks"
        keys=target_keys(self.t)
        with Lease(locks,keys,1,lambda:now[0]) as lease:
            now[0]=2
            with self.assertRaises(LeaseExpired):
                lease.check()
            with self.assertRaises(Busy):
                with Lease(locks,keys,1):
                    pass
        with Lease(locks,keys,1) as next_lease:
            next_lease.check()
            next_lease.cancel()
            with self.assertRaises(LeaseExpired):
                next_lease.check()
        self.assertTrue(list(locks.glob("*.lock")))

    def test_cross_process_lease_and_monitor_ownership(self):
        state=self.root/"state"
        keys=target_keys(self.t)
        env=dict(os.environ,PYTHONPATH=str(HOST))
        script=("from boardtxn_lease import Lease,Busy\n"
                "import json,sys\n"
                "try:\n"
                " with Lease(sys.argv[1],json.loads(sys.argv[2]),10): pass\n"
                "except Busy: sys.exit(3)\n")
        args=[sys.executable,"-c",script,str(state/"leases"),json.dumps(sorted(keys))]
        with Lease(state/"leases",keys,10):
            p=subprocess.run(args,env=env,timeout=10,capture_output=True)
            self.assertEqual(p.returncode,3,p.stderr)
            a=tx.Mock(self.t,self.p)
            _,r=self.run_tx(a)
            self.assertEqual(r["exit_code"],tx.CONTENTION)
            self.assertEqual(a.calls,[])
        self.assertEqual(subprocess.run(args,env=env,timeout=10).returncode,0)

    def test_cleanup_failure_preserves_recovery(self):
        class BrokenClose(tx.Mock):
            def close(self):
                raise OSError("mock close failure")
        _,r=self.run_tx(BrokenClose(self.t,self.p))
        self.assertEqual(r["exit_code"],tx.RECOVERY)
        self.assertEqual(r["cleanup"],"FAIL")
        self.assertEqual(self.run_tx()[1]["exit_code"],tx.RECOVERY)

    def test_json_duplicate_and_nonfinite(self):
        f=self.root/"bad.json"
        for value in ('{"a":1,"a":2}', '{"a":NaN}'):
            f.write_text(value)
            with self.assertRaises(policy.Refused):
                policy.load(f)

    def test_cli_no_live_and_private_paths(self):
        env=dict(os.environ,HOME=str(self.root),USERPROFILE=str(self.root))
        cli=[sys.executable,str(HOST/"boardtxn.py")]
        p=subprocess.run(cli+["live"],env=env,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,tx.REFUSED)
        self.assertIn(b"HUMAN_REQUIRED",p.stderr)
        p=subprocess.run(cli+["demo"],env=env,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout)["physical_acceptance"],"NOT_RUN")
        p=subprocess.run(cli+["plan","--registry",str(self.root/"outside.json"),
                              "--manifest",str(self.root/"outside.json"),"--artifacts",str(self.root)],
                         env=env,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,tx.REFUSED)

if __name__ == "__main__":
    unittest.main()
