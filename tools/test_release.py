import csv,unittest,tempfile,zipfile,math
from pathlib import Path
from package import package
from evaluate import read,evaluate,metrics,final_score,ROOT
from baseline import run
class Tests(unittest.TestCase):
    def test_packets(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            for track in ('blind','assisted'):
                package(track,p)
                with zipfile.ZipFile(p/(track+'.zip')) as z:
                    self.assertEqual('data/anchors.csv' in z.namelist(),track=='assisted')
                    self.assertFalse(any('sizes.json' in f or 'key' in f or '.git/' in f or 'assisted/' in f for f in z.namelist()))
                    z.extractall(p/track)
                d=p/track/'data'
                targets=read(d/'targets.csv',False)
                self.assertEqual(len(targets),40 if track=='blind' else 24)
                with (d/'references.csv').open() as f:
                    refs={r['id'] for r in csv.DictReader(f)}
                self.assertEqual(len(refs),206)
                self.assertTrue(refs.isdisjoint(targets))
                run(p/track,p/'out.csv')
                self.assertEqual(evaluate(track,p/'out.csv'),'Valid submission')
            self.assertRaises(ValueError,evaluate,'blind',p/'out.csv')
    def test_errors(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'test'
            for tail in ('a,1\na,1','a,nan','b,inf','a,0','a,-1','a,1,1'):
                f.write_text('id,total_b\n'+tail)
                self.assertRaises(ValueError,read,f)
    def test_score(self):
        for name in ('l1','l2','l2_5'):
            self.assertAlmostEqual(metrics({'a':2,'b':.5},{'a':1,'b':1})['accuracy_'+name],50)
            self.assertEqual(metrics({'a':1},{'a':1})['accuracy_'+name],100)
        m=metrics({'a':1,'b':4},{'a':1,'b':1})
        self.assertAlmostEqual(math.log(m['error_l2_5']),math.log(4)*.5**.4)
        self.assertEqual(final_score(1,20),100)
        self.assertEqual(final_score(2,20),40)
if __name__=='__main__':unittest.main()
