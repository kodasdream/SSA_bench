"""Offline baseline using the five nearest SI scores with known sizes."""
import csv,statistics,sys
from pathlib import Path
def run(packet,out):
    d=Path(packet)/'data'
    def rows(name):
        with (d/name).open() as f:return list(csv.DictReader(f))
    si={r['id']:float(r['si']) for r in rows('signals.csv') if r['si']}
    refs=rows('references.csv')
    if (d/'anchors.csv').exists():refs+=rows('anchors.csv')
    with open(out,'w',newline='') as f:
        w=csv.writer(f);w.writerow(['id','total_b'])
        for row in rows('targets.csv'):
            i=row['id']
            near=sorted(refs,key=lambda r:(abs(si[r['id']]-si[i]),r['id']))[:5]
            w.writerow([i,statistics.median(float(r['total_b']) for r in near)])
if __name__=='__main__':run(*sys.argv[1:])
