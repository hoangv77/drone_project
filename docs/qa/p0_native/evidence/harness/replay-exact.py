from pathlib import Path
import json
import subprocess
import tempfile
repo=Path(__file__).resolve().parents[5]
out=repo/'docs/qa/p0_native/evidence'
with tempfile.TemporaryDirectory(prefix='p0e-exact-') as scratch:
    subprocess.run(['tar','-x','-C',scratch],input=(repo/'.phase6/p0e/historical-exact.tar').read_bytes(),check=True)
    with (out/'retained-evidence-final.txt').open('x') as log:
        result=subprocess.run(['python3','-m','unittest','discover','-s','docs/qa/phase2d','-v'],cwd=scratch,stdout=log,stderr=subprocess.STDOUT)
    print('Exact canonical replay returncode:',result.returncode)
    raise SystemExit(result.returncode)
