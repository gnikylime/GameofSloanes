import csv, re, sys, tempfile, unittest
from pathlib import Path

import numpy as np
from packings import STEP, audit, delete_best, evaluate, gram, improves, read

class Tests(unittest.TestCase):
    def test_deletion(self):
        rng = np.random.default_rng(123)
        for n in range(4,40):
            x = rng.normal(size=(n,3))+1j*rng.normal(size=(n,3))
            g = gram(x/np.linalg.norm(x,axis=1)[:,None])
            self.assertEqual(delete_best(g)[0], exhaustive(g))

    def test_tied_deletion(self):
        g = np.ones((4,4)) - np.eye(4)
        self.assertEqual(delete_best(g), (1.,3))

    def test_chain(self):
        a = np.deg2rad([0,45,90,135,2,3])
        x = np.array([np.cos(a),np.sin(a)]).T
        records = {(2,6):1.,(2,5):.9999,(2,4):.8}
        result = list(evaluate(x,records))
        self.assertEqual([r[-1] for r in result],['submitted','AUTO','AUTO'])
        self.assertAlmostEqual(result[-1][2],2**-.5)
        records[2,5] = .9
        self.assertEqual([r[-1] for r in evaluate(x,records)],['submitted','stop'])
        del records[2,5]
        self.assertEqual([r[-1] for r in evaluate(x,records)],['submitted'])
        self.assertEqual(next(evaluate(x,{}))[-1],'missing record')

    def test_sporadic(self):
        from unittest.mock import patch
        for d,n in [(16,80),(8,16),(5,51)]:
            x = np.random.default_rng(1).normal(size=(n,d))
            x /= np.linalg.norm(x,axis=1)[:,None]
            with patch('packings.delete_best', side_effect=AssertionError):
                for records in ({(d,n):1.}, {(d,n):1.,(d,n-1):1.}):
                    self.assertEqual([r[-1] for r in evaluate(x,records)],['submitted'])

    def test_deletion_into_regular_range(self):
        x = np.random.default_rng(1).normal(size=(50,5))
        x /= np.linalg.norm(x,axis=1)[:,None]
        scores = {(5,50):1., (5,49):1., (5,48):0.}
        self.assertEqual([(key,status) for key,_,_,status in evaluate(x,scores)],
                         [((5,50),'submitted'), ((5,49),'AUTO'), ((5,48),'stop')])

    def test_boundary(self):
        self.assertTrue(improves(STEP,0))
        self.assertFalse(improves(np.nextafter(STEP,0),0))
        self.assertFalse(improves(.5,.5))

    def test_format(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'2x4_XyZ.txt'
            data = '1 0 0 1 0 0 0 0 0 0 0 0 1 0 0 1'.split()
            path.write_text('\n'.join(data))
            x,creator,_ = read(path)
            for label in ('ABC','AbCd','BGMPV'):
                candidate = Path(td)/f'2x4_{label}.txt'
                candidate.write_bytes(path.read_bytes())
                self.assertEqual(read(candidate)[1],label)
            np.testing.assert_array_equal(x,[[1,0],[0,1],[1j,0],[0,1j]])
            for first in ['nan','inf','2','0','1 2','1\n0']:
                path.write_text('\n'.join([first]+data[1:]))
                with self.assertRaises(ValueError):
                    read(path)
            for bad in ['2x4_AB.txt','2x4_ABCDEF.txt','2x4_4BC.txt']:
                with self.assertRaises(ValueError):
                    read(Path(td)/bad)

def exhaustive(g):
    return min(np.delete(np.delete(g,k,0),k,1).max() for k in range(len(g)))

BOUND = re.compile(r'<tr><td>(\d+)</td><td>(\d+)</td><td>[.0-9]+</td><td>([.0-9]+)</td>')

if __name__=='__main__':
    if len(sys.argv)>1:
        root = Path(sys.argv.pop())
        bounds = {(int(d),int(n)): float(b) for d,n,b in BOUND.findall((root/'README.md').read_text())}
        with tempfile.TemporaryDirectory() as td:
            report = Path(td)/'audit.csv'
            records = audit(root,report)
            assert bounds.keys() == records.keys(), 'Every row needs a numeric lower bound'
            with report.open() as f:
                for row in csv.DictReader(f):
                    x,_,err = read(root/"CurrentBestPackings"/row["file"],True)
                    n,d = x.shape
                    assert err <= STEP, row
                    assert records[d,n] >= bounds[d,n]-STEP, f"{row['file']} is below its lower bound"
                    smaller = records.get((d,n-1))
                    assert smaller is None or not improves(smaller,float(row['best_deletion'])), \
                        f"Deleting a vector from {row['file']} beats the {d}x{n-1} record"
                    g = gram(x)
                    assert row['match']=='True' and exhaustive(g)==float(row['best_deletion']),row
        print(len(records),'published values, lower bounds and exhaustive deletion checks passed')
    unittest.main()
