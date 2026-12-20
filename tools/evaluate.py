"""Offline evaluator. Keep the key and score reports outside participant environments."""
import argparse, csv, math, statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def read(path, prediction=True):
    with open(path,encoding='utf-8-sig',newline='') as f:
        rows=csv.reader(f)
        if next(rows,None)!= (['id','total_b'] if prediction else ['id']):
            raise ValueError('Incorrect header')
        result={}
        for line,row in enumerate(rows,2):
            if len(row)!=(2 if prediction else 1) or not row[0] or row[0] in result:
                raise ValueError(f'Invalid or duplicate row at line {line}')
            x=float(row[1]) if prediction else 1
            if not math.isfinite(x) or x<=0:
                raise ValueError(f'Expected a positive finite number on line {line}')
            result[row[0]]=x
    return result

def metrics(pred,key):
    errors=[abs(math.log(pred[i])-math.log(y)) for i,y in key.items()]
    mean=statistics.mean(errors)
    return dict(n=len(key),score=round(100*math.exp(-mean),4),
        geometric_error=round(math.exp(mean),5) if mean<709 else 'overflow',
        within_2x=sum(x<=math.log(2)+1e-12 for x in errors),
        within_3x=sum(x<=math.log(3)+1e-12 for x in errors))

def evaluate(track,submission,keyfile=None):
    target=set(read(ROOT/'data/targets.csv',False))
    given=set(read(ROOT/'assisted/anchors.csv'))
    hidden=target-given
    assert len(target)==40 and len(given)==16 and len(hidden)==24
    pred=read(submission)
    if set(pred)!=(target if track=='blind' else hidden):
        raise ValueError('Submission IDs must match the track exactly')
    if keyfile is None:return 'Valid submission'
    key=read(keyfile)
    if set(key)!=hidden:raise ValueError('Invalid private key set')
    return metrics(pred,key)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('track',choices=['blind','assisted'])
    p.add_argument('submission',type=Path)
    p.add_argument('--key',type=Path)
    args=p.parse_args()
    print(evaluate(args.track,args.submission,args.key))
