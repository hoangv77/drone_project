"""Archive raw evidence once, then retain small review summaries alongside it."""
import hashlib
import json
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parent/'evidence'
archive = root/'raw-evidence.tar.gz'
manifest_path = root/'RAW_MANIFEST.json'
if archive.exists() or manifest_path.exists():
    raise SystemExit('Refusing to overwrite an existing evidence archive/manifest')
files = sorted(p for p in root.rglob('*') if p.is_file() and p.name != '.gitignore')
manifest = {p.relative_to(root).as_posix():{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                                         'bytes':p.stat().st_size} for p in files}
with tarfile.open(archive, 'w:gz') as tar:
    for p in files: tar.add(p, arcname=p.relative_to(root).as_posix())
manifest_path.write_text(json.dumps({'files':manifest,
    'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest()},indent=2)+'\n')
# Read back every archived member; preserve the live raw trial trees as well.
with tarfile.open(archive) as tar:
    for name, expected in manifest.items():
        assert hashlib.sha256(tar.extractfile(name).read()).hexdigest() == expected['sha256'], name
trace_fields = ('records','ground_truth_records','wire_statuses','mission_records',
                'drone_records','safety_records','native_records')
for p in root.glob('*/clock-*.json'):
    data = json.loads(p.read_text())
    if 'samples' in data:
        data['raw_sample_count'] = len(data.pop('samples'))
        data['raw_evidence'] = 'raw-evidence.tar.gz:'+p.relative_to(root).as_posix()
        p.write_text(json.dumps(data,indent=2)+'\n')
for p in root.glob('*/sitl.json'):
    data = json.loads(p.read_text())
    for trial in data['trials']:
        for field in trace_fields:
            if field in trial: trial[field+'_count'] = len(trial.pop(field))
    data['raw_evidence'] = 'raw-evidence.tar.gz:'+p.relative_to(root).as_posix()
    p.write_text(json.dumps(data,indent=2)+'\n')
for p in root.glob('*-flight-analysis.json'):
    data = json.loads(p.read_text())
    for trial in data['trials']:
        for native in trial['native']:
            native['raw_sample_count'] = len(native.pop('samples', []))
    data['raw_evidence'] = 'raw-evidence.tar.gz:'+p.relative_to(root).as_posix()
    p.write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps({'archived_files':len(files),'archive_bytes':archive.stat().st_size,
                  'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}))
