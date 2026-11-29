"""Windows application-only adapter. No flashing, GPIO, reset or device-default capture."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from hwlab import (Refused, require, validate_binding, verify_artifact, sha_file,
                   pcm_metrics, read_json, dump, valid_command, safe_name)

INVENTORY = r"""
$ErrorActionPreference = 'Stop'
$ports = @(Get-CimInstance Win32_SerialPort | ForEach-Object {
  [pscustomobject]@{port=$_.DeviceID; pnp=$_.PNPDeviceID; name=$_.Name}
})
$devices = @(Get-PnpDevice -PresentOnly | Where-Object {
  $_.InstanceId -like 'USB\*' -or $_.Class -eq 'AudioEndpoint' -or $_.Class -eq 'Ports'
} | ForEach-Object {
  [pscustomobject]@{id=$_.InstanceId; class=$_.Class; name=$_.FriendlyName; status=$_.Status}
})
[pscustomobject]@{ports=$ports;devices=$devices} | ConvertTo-Json -Depth 5 -Compress
"""
IDENTITY = r"""
$ErrorActionPreference = 'Stop'
$all = @(Get-PnpDevice -PresentOnly)
$ports = @(Get-CimInstance Win32_SerialPort | Where-Object {
  $_.DeviceID -eq $env:HWLAB_PORT -and $_.PNPDeviceID -eq $env:HWLAB_SERIAL
})
function Exact($id) {
  $d = @($all | Where-Object {$_.InstanceId -eq $id})
  if ($d.Count -ne 1) { throw 'Missing or ambiguous present PnP device' }
  if ($d[0].Status -ne 'OK') { throw 'PnP device is not OK' }
  $c = (Get-PnpDeviceProperty -InstanceId $id -KeyName 'DEVPKEY_Device_ContainerId').Data
  [pscustomobject]@{id=$d[0].InstanceId; class=$d[0].Class; container=[string]$c}
}
if ($ports.Count -ne 1) { throw 'COM/PNP identity mismatch' }
[pscustomobject]@{port=$ports[0].DeviceID; serial=Exact $env:HWLAB_SERIAL;
  usb=Exact $env:HWLAB_USB; audio=Exact $env:HWLAB_AUDIO} | ConvertTo-Json -Depth 5 -Compress
"""

def powershell(script, extra=None):
    require(sys.platform == "win32", "Windows PnP API unavailable")
    # No command interpolation from a private binding.
    env = os.environ.copy()
    if extra:
        env.update(extra)
    ps = Path(env["SystemRoot"])/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    result = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command",
                             "[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"+script],
                            env=env, capture_output=True, timeout=25, check=True)
    require(len(result.stdout) <= 2*1024*1024, "oversized inventory")
    return json.loads(result.stdout.decode("utf-8-sig"))

def inventory():
    return {"evidence": "HOST_INVENTORY", "private": True, "inventory": powershell(INVENTORY)}

def same_identity(observation, b, c):
    require(observation["port"].casefold() == b["port"].casefold(), "COM changed")
    for key in ("serial", "usb", "audio"):
        require(observation[key]["id"].casefold() == b[key+"_pnp_id"].casefold(), "PnP identity changed")
    root = observation["usb"]["id"].upper()
    vidpid = "USB\\VID_"+c["device"]["vid"]+"&PID_"+c["device"]["pid"]
    require(root.startswith(vidpid+"\\") and observation["serial"]["id"].upper().startswith(vidpid+"&MI_"),
            "wrong composite USB profile")
    require(observation["audio"]["class"].casefold() == "audioendpoint", "not an audio endpoint")
    container = observation["usb"]["container"].strip("{}").lower()
    require(re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", container) and
            container != "00000000-0000-0000-0000-000000000000" and
            all(observation[k]["container"].strip("{}").lower() == container for k in ("serial","audio")),
            "cannot establish common device container; owner must investigate")

def recorder_files(directory, expected):
    directory = Path(directory).resolve(strict=True)
    require(directory.is_dir(), "recorder directory missing")
    actual = {}
    for p in directory.rglob("*"):
        require(not p.is_symlink() and not getattr(p, "is_junction", lambda: False)(),
                "recorder contains link/junction")
        if p.is_file():
            rel = p.relative_to(directory).as_posix()
            require(safe_name(rel) in expected and p.resolve().is_relative_to(directory),
                    "unapproved recorder file")
            actual[rel] = sha_file(p)
    require(actual == expected, "recorder deployment hash/inventory mismatch")
    return directory/"UsbAudioCapture.exe"

REPLY = re.compile(r"(ACK|OK|ERR) id=(\d{1,10}) (.*)")
class Cdc:
    """One in-flight command, exact ACK/terminal association, no fallback to v1."""
    def __init__(self, transport):
        self.transport = transport
        self.last_id = None
        self.pending = bytearray()
    def command(self, command, timeout=4):
        require(valid_command(command), "invalid typed command")
        tx = (command+"\n").encode("ascii")
        send = time.monotonic_ns()
        require(self.transport.write(tx) == len(tx), "partial serial write")
        limit = time.monotonic()+timeout
        ack = None
        ack_ns = None
        lines = []
        while time.monotonic() < limit:
            chunk = self.transport.read(256)
            self.pending.extend(chunk)
            require(len(self.pending) <= 4096, "overlong CDC response")
            while b"\n" in self.pending:
                raw, _, rest = self.pending.partition(b"\n")
                self.pending = bytearray(rest)
                line = raw.rstrip(b"\r").decode("ascii", errors="strict")
                match = REPLY.fullmatch(line)
                require(match is not None, "unexpected/unversioned response")
                kind, ident, detail = match.groups()
                ident = int(ident)
                require(0 <= ident <= 0xffffffff, "invalid command id")
                lines.append(line)
                require(len(lines) <= 2, "unexpected extra response")
                if kind == "ACK":
                    require(ack is None and detail == "ADMITTED" and
                            (self.last_id is None or (ident-self.last_id)&0xffffffff == 1),
                            "stale/duplicate/nonconsecutive ACK")
                    ack, ack_ns = ident, time.monotonic_ns()
                    continue
                require(ack is not None and ident == ack, "terminal without matching admission")
                require(not self.pending, "unexpected trailing CDC bytes")
                self.last_id = ident
                verb = command.split(" ",1)[0]
                if kind == "OK":
                    require(detail.startswith(verb), "wrong terminal operation")
                return {"command": command, "id": ident, "outcome": kind, "detail": detail,
                        "send_ns": send, "ack_ns": ack_ns, "terminal_ns": time.monotonic_ns(),
                        "lines": lines}
        raise Refused("CDC command timeout; no automatic retry")

class WindowsLive:
    mode = "live"
    def __init__(self, c, b):
        self.c, self.b = c, validate_binding(c,b)
        self.transport = self.cdc = self.recorder = None
        self.verified = self.identified = self.installed = False
        self.command_log = []
        self.session_verified = False
        self.log_path = None
    def check(self):
        validate_binding(self.c, self.b)
        e = {"HWLAB_PORT": self.b["port"], "HWLAB_SERIAL": self.b["serial_pnp_id"],
             "HWLAB_USB": self.b["usb_pnp_id"], "HWLAB_AUDIO": self.b["audio_pnp_id"]}
        obs = powershell(IDENTITY,e)
        same_identity(obs,self.b,self.c)
        return obs
    def open(self):
        require(self.verified and self.identified and self.installed, "installation gate missing")
        if self.cdc is None:
            self.check()
            import serial
            # DTR is intentionally asserted for the application control session; never ROM/reset.
            s = serial.Serial(port=None, baudrate=115200, timeout=.1, write_timeout=2,
                              rtscts=False, dsrdtr=False, xonxoff=False)
            s.port = self.b["port"]
            s.rts = False
            s.dtr = True
            s.open()
            self.transport = s
            self.cdc = Cdc(s)
            time.sleep(.25)
            self.check()
            first = self.cdc.command("STATUS")
            self.record(first)
            self.status(first)
            self.session_verified = True
    def record(self, reply):
        self.command_log.append(reply)
        if self.log_path is not None:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(reply, allow_nan=False)+"\n")
    def status(self, reply):
        require(reply["outcome"] == "OK" and reply["detail"].startswith("STATUS "), "STATUS refused")
        fields = {}
        for token in reply["detail"].split()[1:]:
            k, sep, v = token.partition("=")
            require(sep and k not in fields, "malformed STATUS")
            fields[k] = v
        require(fields.get("engine") == self.c["device"]["engine"], "wrong running engine")
        numeric = ("session", "generation", "active", "underflows", "fifo_short", "stale_audio",
                   "completion_fail", "audio_push_fail", "render_calls", "render_total_us",
                   "render_max_us", "render_over_1ms", "heap_free", "heap_largest",
                   "stack_synth", "stack_usb", "clips", "cancel_app_max_packets")
        require(all(re.fullmatch(r"[0-9]+",fields.get(k,"")) for k in numeric), "missing status telemetry")
        out = {k:int(fields[k]) for k in numeric}
        require(out["completion_fail"] == 0 and out["audio_push_fail"] == 0,
                "target invariant counters nonzero")
        return out
    def send(self, command, expect="OK"):
        self.open()
        self.check()
        try:
            result = self.cdc.command(command)
        except (Exception, KeyboardInterrupt) as e:
            self.record({"command":command,"error":type(e).__name__,"reason":str(e)[:1000],"time_ns":time.monotonic_ns()})
            raise
        self.record(result)
        require(result["outcome"] == expect, "unexpected command outcome")
        if command == "STATUS":
            result["telemetry"] = self.status(result)
        if command == "CANCEL":
            require("app_queue_invalidated=1" in result["detail"] and "usb_fifo_recall=0" in result["detail"],
                    "unexpected cancellation semantics")
        return result
    def capture(self,s,root):
        self.open()
        for control, value in sorted(s.get("controls",{}).items()):
            self.send(control+" "+str(value))
        before = self.send("STATUS")
        self.check()
        exe = recorder_files(self.b["recorder_dir"], self.b["recorder_manifest"])
        output = root/(s["id"]+".wav")
        stdout = root/(s["id"]+".capture.stdout.txt")
        stderr = root/(s["id"]+".capture.stderr.txt")
        args = [str(exe),"--device-id",self.b["endpoint_id"],"--mode","exclusive",
                "--implementation","direct-client","--format","pcm16","--buffer-ms","10",
                "--strict-continuity","false","--seconds",str(s["seconds"]),"--output",str(output.resolve())]
        replies = []
        start = time.monotonic_ns()
        with stdout.open("xb") as out, stderr.open("xb") as err:
            child = subprocess.Popen(args, cwd=exe.parent, stdout=out, stderr=err)
            try:
                time.sleep(2)
                require(child.poll() is None, "recorder terminated before stimulus")
                replies.append(self.send(s["command"]))
                if "cancel_after" in s:
                    time.sleep(s["cancel_after"])
                    require(child.poll() is None, "capture ended before cancel")
                    replies.append(self.send("CANCEL"))
                if s["action"] == "endurance":
                    # Cycle a phrase; use time bounds, not unbounded retry.
                    stop = time.monotonic()+s["seconds"]+30
                    while child.poll() is None and time.monotonic() < stop:
                        try:
                            child.wait(timeout=12)
                        except subprocess.TimeoutExpired:
                            # Recorder may be in its file-writing phase after requested duration.
                            if time.monotonic_ns()-start < (s["seconds"]-5)*1_000_000_000:
                                replies.append(self.send(s["command"]))
                require(child.wait(timeout=s["seconds"]+30 if s["action"]=="capture" else 30) == 0,
                        "recorder returned failure")
            finally:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=5)
        self.check()
        after = self.send("STATUS")
        self.send("CANCEL")
        for control, value in (("RATE",100),("PITCH",0),("STRESS",100),("VOICE",1)):
            self.send(control+" "+str(value))
        r = read_json(output.with_suffix(".receipt.json"))
        m = pcm_metrics(output)
        raw = output.with_suffix(".raw")
        require(r.get("schema") == "usb-audio-capture-direct-v3" and r.get("mode") == "Exclusive" and
                r.get("requestedSeconds") == s["seconds"] and r.get("recordingDisposition") == "PASS" and
                r.get("capturedFrames") == m["frames"] and r.get("enoughFrames") is True and
                r.get("rawPath") == raw.name and raw.stat().st_size == m["frames"]*4 and
                r.get("rawSha256") == sha_file(raw) and m["active_frames"] > 0, "incomplete or silent capture")
        require(r.get("waveFormat",{}).get("sampleRate") == 48000 and
                r["waveFormat"].get("channels") == 2 and r["waveFormat"].get("bitsPerSample") == 16,
                "recorder format mismatch")
        # Do not equate recorder success with strict source continuity or intelligibility.
        data = {"media":output.name,"metrics":m,"recorder_receipt":output.with_suffix(".receipt.json").name,
                "recorder_start_ns":start,"replies":replies,"before":before,"after":after,
                "timing":"host monotonic command timestamps; recorder startup not synchronized; "
                         "onset/cancel-to-silence alignment NOT_RUN",
                "strict_source_continuity":"NOT_RUN: no firmware sequence oracle",
                "recorder_strict_outcome":r.get("strictOutcome")}
        if s["action"] == "endurance":
            data["endurance_boundary"]="30-minute capture request; actual frame duration in metrics; repeated phrase commands"
        return "PASS","AUDIO_CAPTURE",data
    def execute(self, s, root, c):
        action=s["action"]
        self.log_path = root/"cdc-private.jsonl"
        if action=="artifact":
            result=verify_artifact(c,self.b["artifact_zip"])
            self.recorder=recorder_files(self.b["recorder_dir"], self.b["recorder_manifest"])
            self.verified=True
            return "PASS","HOST_ARTIFACT",result
        if action=="inventory":
            obs=self.check()
            self.identified=True
            return "PASS","HOST_INVENTORY",obs
        if action=="manual":
            if not self.installed:
                # Owner attestation enables application-only measurement, not a flash-verification PASS.
                self.installed=True
                return "NOT_RUN","HUMAN_REQUIRED",{"reason":"owner attested installation; lab did not flash or verify installed bytes"}
            return "NOT_RUN","HUMAN_REQUIRED",{"reason":s["reason"]}
        if action=="command":
            reply=self.send(s["command"],s["expect"])
            return "PASS","APPLICATION_WITNESS",reply
        if action in ("capture","endurance"):
            return self.capture(s,root)
        raise Refused("unknown live action")
    def close(self):
        # Closing DTR terminates this firmware's session. No automatic reset, reconnect or flash.
        if self.transport is not None:
            self.transport.close()
            self.transport=None
