"""Offline CLI option compatibility only; never connect to a serial device."""
import importlib.metadata
import subprocess
import sys
from pathlib import Path
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from boardtxn import fixture
from boardtxn_policy import ESPTOOL, flash_plan

assert importlib.metadata.version("esptool") == ESPTOOL
with tempfile.TemporaryDirectory() as tmp:
    _,m=fixture(Path(tmp))
    plan=flash_plan(m,"COM999")
    p=subprocess.run([sys.executable,"-m","esptool","--help"],capture_output=True,text=True,timeout=30,check=True)
    for word in ("--before","--after","no_reset","--connect-attempts","--no-stub","read_mac","flash_id",
                 "write_flash","verify_flash"):
        assert word in p.stdout,word
    for key in ("rom","flash_metadata","write","verify"):
        argv=plan[key]
        # Help exits in argparse before opening a port; no invocation with images.
        command=next(x for x in argv if x in ("read_mac","flash_id","write_flash","verify_flash"))
        prefix=argv[:argv.index(command)]
        result=subprocess.run([sys.executable]+prefix[1:]+[command,"--help"],capture_output=True,
                              text=True,timeout=30,check=True)
        if key=="write":
            for option in ("--flash_mode","--flash_size","--flash_freq"):
                assert option in result.stdout,option
    print("esptool "+ESPTOOL+" offline help/option checks PASS; ROM/flash/DTR/RTS NOT_RUN")
