"""Create deterministic participant packets from an explicit allowlist."""
import csv, io, zipfile, argparse, hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def package(track,dest):
    dest.mkdir(exist_ok=True,parents=True)
    file=dest/(track+'.zip')
    with zipfile.ZipFile(file,'w') as archive:
        def put(name,content):
            item=zipfile.ZipInfo(name)
            item.external_attr=0o100644 << 16
            archive.writestr(item,content,compress_type=zipfile.ZIP_DEFLATED)
        for name in ['index.json','efforts.json','observations.csv','scores.csv','sources.csv','benchmarks.csv','models.csv','coverage.csv','architecture.csv','signals.csv','references.csv']:
            put('data/'+name,(root/'data'/name).read_bytes())
        for directory,ext in [('raw','csv'),('api','json')]:
            for f in sorted((root/'data'/directory).glob('*.'+ext)):
                put(f.relative_to(root).as_posix(),f.read_bytes())
        put('DATA.md',(root/'DATA.md').read_bytes())
        ids=[r['id']for r in csv.DictReader((root/'data/targets.csv').read_text().splitlines())]
        hint='No private size references are provided.'
        if track=='assisted':
            anchors=(root/'assisted/anchors.csv').read_bytes()
            put('data/anchors.csv',anchors)
            known={r['id'] for r in csv.DictReader(io.StringIO(anchors.decode()))}
            ids=[i for i in ids if i not in known]
            hint='Use data/anchors.csv as 16 additional uncertain size references. They are excluded from your submission.'
        assert len(ids)==(40 if track=='blind' else 24)
        put('data/targets.csv','id\n'+'\n'.join(ids)+'\n')
        put('submission_template.csv','id,total_b\n'+''.join(i+',\n'for i in ids))
        put('TASK.md',(root/'TASK.md').read_text().replace('{TRACK}',track.title()).replace('{HINT}',hint))
    print(file,hashlib.sha256(file.read_bytes()).hexdigest())

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dest',type=Path)
    args=p.parse_args()
    for track in ('blind','assisted'):package(track,args.dest)
