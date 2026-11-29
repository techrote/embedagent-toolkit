"""Build and verify a self-contained source evaluator ZIP, no hardware/private files."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
FILES = ("README.md","KICKOFF.md","LOCAL-WINDOWS.md","binding.example.json","requirements-live.txt",
         "run-hwlab.cmd","hwlab.py","windows_adapter.py","test_hwlab.py","pack.py",
         "campaigns/microvox.json","campaigns/lpc-speak.json")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--head",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if len(a.head)!=40 or any(c not in "0123456789abcdef" for c in a.head):
        raise SystemExit("literal git head required")
    actual=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    if actual!=a.head:
        raise SystemExit("checkout head mismatch")
    tree=subprocess.check_output(["git","rev-parse","HEAD^{tree}"],cwd=ROOT,text=True).strip()
    repo=Path(subprocess.check_output(["git","rev-parse","--show-toplevel"],cwd=ROOT,text=True).strip())
    payload={}
    for name in FILES:
        p=ROOT/name
        rel=p.relative_to(repo).as_posix()
        # Commit bytes, not working-tree newline conversions.
        content=subprocess.check_output(["git","show",a.head+":"+rel],cwd=ROOT)
        payload[name]=content
    manifest={"schema":1,"source_head":a.head,"source_tree":tree,
              "files":{name:hashlib.sha256(data).hexdigest() for name,data in payload.items()}}
    payload["manifest.json"]=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.out,"x",zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(payload.items()):
            i=zipfile.ZipInfo(name,date_time=(2026,11,29,0,0,0))
            i.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(i,data)
    with tempfile.TemporaryDirectory(prefix="HWLAB extracted ") as td:
        with zipfile.ZipFile(a.out) as z:
            if z.testzip() or set(z.namelist())!=set(payload):
                raise SystemExit("archive inventory/CRC mismatch")
            for name,expected in payload.items():
                if z.read(name)!=expected: raise SystemExit("archive mismatch")
            z.extractall(td)
        subprocess.run([sys.executable,"-m","unittest","-v","test_hwlab"],cwd=td,check=True)
    print(json.dumps({"outcome":"PASS","source_head":a.head,"source_tree":tree,
                      "archive_sha256":hashlib.sha256(a.out.read_bytes()).hexdigest(),"files":len(payload),
                      "evidence":"MOCK","hardware_accessed":False}))
if __name__=="__main__":
    main()
