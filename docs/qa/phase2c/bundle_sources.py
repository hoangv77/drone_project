"""Preserve exact source snapshots behind intermediate/final evidence hashes."""
import hashlib
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parent/'evidence'


def main():
    output=ROOT/'source-snapshots';output.mkdir(exist_ok=True)
    rows=[]
    for name in ('qualified-campaign','final-qualified'):
        evidence=ROOT/name;validation=json.loads((evidence/'validation.json').read_text())
        workspace=Path(validation['workspace'])
        hashes=json.loads((evidence/'source-hashes.json').read_text())
        rows.append(bundle(output/name,workspace/'source',hashes))
    trace=Path('/var/tmp/drone-phase2c-adapter-trace')
    rows.append(bundle(output/'adapter-trace',trace/'source',json.loads((trace/'source-hashes.json').read_text())))
    (output/'MANIFEST.json').write_text(json.dumps(rows,indent=2)+'\n')
    print('Preserved source inputs:',sum(row['files'] for row in rows))


def bundle(target,source,hashes):
    archive=target.with_suffix('.tar.gz')
    if archive.exists():raise RuntimeError('Refusing to overwrite '+str(archive))
    with tarfile.open(archive,'w:gz') as tar:
        for name,expected in hashes.items():
            path=source/name
            assert hashlib.sha256(path.read_bytes()).hexdigest()==expected,name
            tar.add(path,arcname=name)
    with tarfile.open(archive) as tar:
        for name,expected in hashes.items():
            assert hashlib.sha256(tar.extractfile(name).read()).hexdigest()==expected,name
    return dict(archive=archive.name,files=len(hashes),sha256=hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__=='__main__':main()
