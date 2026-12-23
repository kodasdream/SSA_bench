"""Offline evaluator. Keep the key and score reports outside participant environments."""
import argparse, contextlib, csv, io, math, statistics, tempfile, zipfile
from pathlib import Path
from baseline import run as baseline
from package import package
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
    """error_* are typical multiplicative errors: exp of the power mean of the absolute log errors."""
    errors=[abs(math.log(pred[i])-math.log(y)) for i,y in key.items()]
    top=max(errors)
    result=dict(n=len(key))
    for name,p in (('l1',1),('l2',2),('l2_5',2.5)):
        # Dividing by the largest error first keeps the powers finite.
        mean=top*statistics.mean((x/top)**p for x in errors)**(1/p) if top else 0.0
        result['error_'+name]=math.exp(min(mean,700))
        result['accuracy_'+name]=100*math.exp(-mean)
    result['within_2x']=sum(x<=math.log(2)+1e-12 for x in errors)
    result['within_3x']=sum(x<=math.log(3)+1e-12 for x in errors)
    return result

def baseline_accuracy(track,key):
    """L2.5 accuracy of tools/baseline.py on the same track and key."""
    with tempfile.TemporaryDirectory() as t:
        t=Path(t)
        with contextlib.redirect_stdout(io.StringIO()):package(track,t)
        with zipfile.ZipFile(t/(track+'.zip')) as z:z.extractall(t/'packet')
        baseline(t/'packet',t/'out.csv')
        return metrics(read(t/'out.csv'),key)['accuracy_l2_5']

def final_score(error,base):
    return (100+base)/error-base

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
    result=metrics(pred,key)
    base=baseline_accuracy(track,key)
    result=dict(score=final_score(result['error_l2_5'],base),baseline=base,**result)
    return {k:round(v,4) if isinstance(v,float) else v for k,v in result.items()}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('track',choices=['blind','assisted'])
    p.add_argument('submission',type=Path)
    p.add_argument('--key',type=Path)
    args=p.parse_args()
    print(evaluate(args.track,args.submission,args.key))
