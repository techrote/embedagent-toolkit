"""Mock-only qualification; no attached hardware is accessed."""
import copy
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import hwlab as h
import windows_adapter as w

ROOT = Path(__file__).resolve().parent

def pilot(name="microvox"):
    return h.validate(h.read_json(ROOT/"campaigns"/(name+".json")))

def binding(c):
    endpoint="{0.0.1.00000000}.{AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA}"
    return {"schema":1,"campaign_sha256":h.digest(c),"device_alias":"mock-s3",
            "expires_utc":(h.utcnow()+dt.timedelta(hours=2)).isoformat(),
            "authorized_actions":["open-cdc","send-tts","capture-uac"],
            "owner_confirmation":"AUTHORIZED_LOCAL_TTS_EVALUATION",
            "port":"COM13","serial_pnp_id":"USB\\VID_303A&PID_80B1&MI_02\\TEST",
            "usb_pnp_id":"USB\\VID_303A&PID_80B1\\TEST",
            "audio_pnp_id":"SWD\\MMDEVAPI\\"+endpoint,"endpoint_id":endpoint,
            "artifact_zip":"local.zip","recorder_dir":"local-recorder",
            "recorder_manifest":{"UsbAudioCapture.exe":"a"*64},
            "installation_attestation":{"source_sha":c["source"]["sha"],
                                       "app_sha256":c["artifact"]["app_sha256"],
                                       "recovery_plan":"Mock recovery plan","owner_verified":True}}

class Contract(unittest.TestCase):
    def test_pilots(self):
        for name in ("microvox","lpc-speak"):
            c=pilot(name)
            self.assertEqual(len(c["steps"]),39)
            self.assertEqual(sum(s["action"]=="capture" for s in c["steps"]),19)
            self.assertEqual(sum(s["action"]=="endurance" for s in c["steps"]),1)
    def test_unknown_action(self):
        c=pilot()
        c["steps"][3]["action"]="shell"
        with self.assertRaises(h.Refused): h.validate(c)
    def test_duplicate_step(self):
        c=pilot()
        c["steps"][4]["id"]=c["steps"][3]["id"]
        with self.assertRaises(h.Refused): h.validate(c)
    def test_no_install_gate(self):
        c=pilot()
        c["steps"][2],c["steps"][3]=c["steps"][3],c["steps"][2]
        with self.assertRaises(h.Refused): h.validate(c)
    def test_injection(self):
        c=pilot()
        c["steps"][3]["command"]="STATUS\nSAY injected"
        with self.assertRaises(h.Refused): h.validate(c)
    def test_unknown_schema_and_nonfinite(self):
        c=pilot()
        c["schema"]=True
        with self.assertRaises(h.Refused): h.validate(c)
        for s in (b'{"a":1,"a":2}', b'{"v":NaN}'):
            with self.assertRaises(h.Refused): h.json_value(s)
    def test_control_bounds(self):
        c=pilot()
        s=next(s for s in c["steps"] if s["action"]=="capture")
        s["controls"]={"PITCH":1201}
        with self.assertRaises(h.Refused): h.validate(c)
    def test_binding(self):
        c=pilot()
        h.validate_binding(c,binding(c))
        for mutate in (
            lambda b:b.update(campaign_sha256="b"*64),
            lambda b:b.update(expires_utc="2000-01-01T00:00:00Z"),
            lambda b:b.update(port="AUTO"),
            lambda b:b.update(authorized_actions=["open-cdc","send-tts","capture-uac","flash"]),
            lambda b:b.update(owner_confirmation=""),
            lambda b:b.update(endpoint_id="different"),
            lambda b:b["installation_attestation"].update(owner_verified=False),
            lambda b:b["recorder_manifest"].update({"../unsafe":"c"*64})):
            b=binding(c)
            mutate(b)
            with self.assertRaises(h.Refused): h.validate_binding(c,b)

class Artifact(unittest.TestCase):
    def make(self,folder,fault=None):
        c=pilot()
        filename=Path(folder)/"fake.zip"
        app=b"fixture-app"
        c["artifact"]["app_sha256"]=h.sha_bytes(app)
        c["artifact"]["app_bytes"]=len(app)
        images=[("0x0","flash/boot.bin",b"boot"),("0x8000","flash/partition.bin",b"part"),
                ("0x10000","flash/app.bin",app)]
        r={"schema":2,"source_sha":c["source"]["sha"],"specimen":c["artifact"]["specimen"],
           "target":"esp32s3","no_psram":True,
           "flash_settings":{"flash_mode":"dio","flash_size":"4MB","flash_freq":"80m"},
           "write_flash_args":["--flash_mode","dio","--flash_size","4MB","--flash_freq","80m"],
           "flash_tuple":[{"offset":o,"artifact_path":p,"bytes":len(d),"sha256":h.sha_bytes(d)}
                          for o,p,d in images]}
        if fault=="offset": r["flash_tuple"][2]["offset"]="0x9000"
        if fault=="source": r["source_sha"]="a"*40
        if fault=="settings": r["flash_settings"]["flash_size"]="8MB"
        if fault=="image": r["flash_tuple"][2]["sha256"]="b"*64
        with zipfile.ZipFile(filename,"w") as z:
            z.writestr(c["artifact"]["specimen"]+"-target-receipt.json",h.canonical(r))
            z.writestr("idf-commit.txt",c["source"]["idf_commit"]+"\n")
            z.writestr("source.txt",c["source"]["sha"]+"\n")
            for _,p,d in images: z.writestr(p,d)
            if fault=="traversal": z.writestr("../outside",b"bad")
            if fault=="duplicate": z.writestr("FLASH/APP.BIN",b"bad")
        c["artifact"]["sha256"]=h.sha_file(filename)
        return c,filename
    def test_archive(self):
        with tempfile.TemporaryDirectory() as td:
            c,z=self.make(td)
            self.assertEqual([v[0] for v in h.verify_artifact(c,z)["flash_tuple"]],[0,0x8000,0x10000])
            c["artifact"]["sha256"]="f"*64
            with self.assertRaises(h.Refused): h.verify_artifact(c,z)
    def test_bad_archives(self):
        for fault in ("offset","source","settings","image","traversal","duplicate"):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as td:
                c,z=self.make(td,fault)
                with self.assertRaises(h.Refused): h.verify_artifact(c,z)

class Runner(unittest.TestCase):
    def test_both_campaigns(self):
        with tempfile.TemporaryDirectory() as td:
            for name in ("microvox","lpc-speak"):
                c=pilot(name)
                root,r=h.run(c,h.Mock(),td)
                self.assertEqual(r["outcome"],"PASS")
                self.assertEqual(h.replay(root),r)
                self.assertEqual(r["physical_acceptance"],"NOT_RUN")
                self.assertTrue(all(s["evidence"]=="MOCK" for s in r["steps"]))
                self.assertNotIn("data",h.redact(root)["steps"][0])
                self.assertNotIn("files",h.redact(root))
    def test_fault_and_no_replay_of_later_steps(self):
        with tempfile.TemporaryDirectory() as td:
            root,r=h.run(pilot(),h.Mock("status-start"),td)
            self.assertEqual(r["outcome"],"FAIL")
            self.assertEqual(r["steps"][3]["outcome"],"FAIL")
            self.assertTrue(all(s["outcome"]=="BLOCKED" for s in r["steps"][4:]))
            self.assertEqual(h.replay(root),r)
    def test_interrupt_preserves_receipts(self):
        class Interrupted(h.Mock):
            def execute(self,*args): raise KeyboardInterrupt()
        with tempfile.TemporaryDirectory() as td:
            root,r=h.run(pilot(),Interrupted(),td)
            self.assertEqual(r["outcome"],"FAIL")
            self.assertEqual(h.replay(root),r)
    def test_capture_tamper_and_extra_file(self):
        with tempfile.TemporaryDirectory() as td:
            root,_=h.run(pilot(),h.Mock(),td)
            extra=root/"extra"
            extra.write_text("unexpected")
            with self.assertRaises(h.Refused): h.replay(root)
            extra.unlink()
            media=root/"hello-world.wav"
            with media.open("ab") as f: f.write(b"extra")
            with self.assertRaises(h.Refused): h.replay(root)
    def test_false_acceptance(self):
        with tempfile.TemporaryDirectory() as td:
            root,r=h.run(pilot(),h.Mock(),td)
            r["physical_acceptance"]="PASS"
            (root/"receipt.json").write_bytes(h.canonical(r))
            with self.assertRaises(h.Refused): h.replay(root)
    def test_lease(self):
        with tempfile.TemporaryDirectory() as td:
            with h.Lease(td,"USB-IDENTITY"):
                with self.assertRaises(h.Refused):
                    with h.Lease(td,"usb-identity"): pass
            with h.Lease(td,"usb-identity"): pass
    def test_cli_dry_run(self):
        p=subprocess.run([sys.executable,str(ROOT/"hwlab.py"),"plan",str(ROOT/"campaigns/microvox.json")],
                         check=True,capture_output=True,text=True,timeout=10)
        self.assertFalse(json.loads(p.stdout)["hardware_accessed"])

class FakeSerial:
    def __init__(self,chunks,short=False):
        self.chunks=list(chunks)
        self.short=short
    def write(self,data):
        return len(data)-int(self.short)
    def read(self,n):
        return self.chunks.pop(0) if self.chunks else b""

class WindowsContracts(unittest.TestCase):
    def test_cdc_fragmented(self):
        c=w.Cdc(FakeSerial([b"ACK id=7 AD",b"MITTED\r\nOK id=7 STATUS engine=MICROVOX\r\n",
                            b"ACK id=8 ADMITTED\r\nERR id=8 RANGE\r\n"]))
        self.assertEqual(c.command("STATUS")["id"],7)
        self.assertEqual(c.command("RATE 999")["outcome"],"ERR")
    def test_cdc_rejections(self):
        for chunks,short in (([b"OK id=2 STATUS x\n"],False),
                             ([b"ACK id=1 ADMITTED\nOK id=2 STATUS x\n"],False),
                             ([b"ACK id=1 ADMITTED\nOK id=1 SAY x\n"],False),
                             ([b"OK STATUS\n"],False),
                             ([],True)):
            with self.subTest(chunks=chunks):
                with self.assertRaises(h.Refused): w.Cdc(FakeSerial(chunks,short)).command("STATUS")
    def test_cdc_stale(self):
        c=w.Cdc(FakeSerial([b"ACK id=7 ADMITTED\nOK id=7 STATUS x\n",
                            b"ACK id=7 ADMITTED\nOK id=7 STATUS x\n"]))
        c.command("STATUS")
        with self.assertRaises(h.Refused): c.command("STATUS")
    def test_cdc_wrap(self):
        c=w.Cdc(FakeSerial([b"ACK id=4294967295 ADMITTED\nOK id=4294967295 STATUS x\n",
                            b"ACK id=0 ADMITTED\nOK id=0 STATUS x\n"]))
        self.assertEqual(c.command("STATUS")["id"],4294967295)
        self.assertEqual(c.command("STATUS")["id"],0)
    def test_exact_identity(self):
        c=pilot()
        b=binding(c)
        obs={"port":b["port"]}
        for k in ("serial","usb","audio"):
            obs[k]={"id":b[k+"_pnp_id"],"class":"AudioEndpoint" if k=="audio" else "USB",
                    "container":"aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"}
        w.same_identity(obs,b,c)
        for change in ("port","container","pid","audio-class"):
            bad=copy.deepcopy(obs)
            if change=="port": bad["port"]="COM14"
            if change=="container": bad["audio"]["container"]="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
            if change=="pid": bad["usb"]["id"]="USB\\VID_303A&PID_80B2\\OTHER"
            if change=="audio-class": bad["audio"]["class"]="Media"
            with self.assertRaises(h.Refused): w.same_identity(bad,b,c)
    def test_recorder_custody(self):
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/"UsbAudioCapture.exe"
            exe.write_bytes(b"synthetic, never executable")
            manifest={exe.name:h.sha_file(exe)}
            self.assertEqual(w.recorder_files(td,manifest),exe.resolve())
            (Path(td)/"foreign.dll").write_bytes(b"extra")
            with self.assertRaises(h.Refused): w.recorder_files(td,manifest)

if __name__=="__main__":
    unittest.main(verbosity=2)
