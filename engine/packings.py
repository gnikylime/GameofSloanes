"""Read-only leaderboard audit and candidate evaluation. Vectors are stored as rows."""
from pathlib import Path
import argparse, re, csv
import numpy as np

STEP = 1e-8
NAME = r'([1-9][0-9]*)x([1-9][0-9]*)_([A-Za-z]{3,5})\.txt'
NUMBER = r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
ROW = re.compile(r'<tr><td>(\d+)</td><td>(\d+)</td><td>([.0-9]+)</td>.*?href="CurrentBestPackings/([^"]+)"')

def read(path, legacy=False):
    pattern = NAME if not legacy else NAME.replace('[A-Za-z]{3,5}', '[A-Za-z0-9-]+')
    m = re.fullmatch(pattern, path.name)
    if not m:
        raise ValueError(f'Invalid filename {path.name}. Expected e.g. 3x8_ABC.txt')
    d,n = map(int,m.group(1,2))
    if d<2 or n<d+2:
        raise ValueError('This table covers d >= 2 and n >= d+2')
    lines = path.read_text(encoding='utf-8-sig').splitlines()
    if legacy:
        lines = ' '.join(lines).split()
    if len(lines)!=2*d*n:
        raise ValueError(f'{path.name}: expected {2*d*n} entries, received {len(lines)}')
    for j,s in enumerate(lines,1):
        if not re.fullmatch(NUMBER,s.strip()):
            raise ValueError(f'{path.name}: invalid number on line {j}')
    a,b = np.array(lines,float).reshape(2,n,d)
    with np.errstate(all='ignore'):
        x = a+1j*b
        norms = np.linalg.norm(x,axis=1)
    if not np.isfinite(norms).all() or min(norms)<=0:
        raise ValueError(f'{path.name}: zero or nonfinite vector norm')
    err = abs(norms-1).max()
    if not legacy and err>1e-8:
        raise ValueError(f'Vector {abs(norms-1).argmax()+1} has norm {norms[abs(norms-1).argmax()]:.15g}')
    return x/norms[:,None],m[3],err

def gram(x):
    g = abs(x.conj() @ x.T)
    np.fill_diagonal(g,0)
    return np.maximum(g,g.T)

def delete_best(g):
    # Only endpoints of a maximizing pair can strictly reduce coherence.
    i,j = np.unravel_index(g.argmax(),g.shape)
    best = (g.max(),len(g)-1)
    for k in (i,j):
        mask = np.arange(len(g))!=k
        score = g[np.ix_(mask,mask)].max()
        if score<best[0]:
            best = score,int(k)
    return best

def improves(old,new):
    return old-new>=STEP

def evaluate(x,records):
    n,d = x.shape
    ids = list(range(n))
    g = gram(x)
    while True:
        key = d,len(ids)
        if key not in records:
            yield key,ids.copy(),g.max(),'missing record'
            return
        ok = improves(records[key],g.max())
        yield key,ids.copy(),g.max(),('AUTO' if len(ids)<n else 'submitted') if ok else 'stop'
        # The deletion target must be a listed regular size.
        target = len(ids) - 1
        if not ok or not (2 <= d <= 7 and d+2 <= target <= 49):
            return
        if (d, target) not in records:
            return
        _,k = delete_best(g)
        ids.pop(k)
        g = np.delete(np.delete(g,k,0),k,1)

def audit(root,output):
    rows = ROW.findall((root/'README.md').read_text())
    folder = root/'CurrentBestPackings'
    if not rows or {r[3] for r in rows}!={p.name for p in folder.glob('*.txt')}:
        raise ValueError('README links and packing inventory differ')
    records = {}
    with output.open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['file','published','computed','match','max_norm_error','best_deletion','removed_index_1_based'])
        for ds,ns,mu,name in rows:
            x,_,err = read(folder/name,True)
            n,d = x.shape
            if (d,n)!=(int(ds),int(ns)) or (d,n) in records:
                raise ValueError(name)
            g = gram(x)
            records[d,n] = g.max()
            val,k = delete_best(g)
            writer.writerow([name,mu,g.max(),f'{g.max():.8f}'==mu,err,val,k+1])
    return records

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository',type=Path)
    p.add_argument('files',type=Path,nargs='*')
    p.add_argument('--audit',type=Path,default=Path('audit.csv'))
    p.add_argument('--export',type=Path,help='New directory for a single submission preview')
    args = p.parse_args()
    if args.export and len(args.files)!=1:
        p.error('Export one submission at a time')
    records = audit(args.repository,args.audit)
    print(f'Audited {len(records)} records. See {args.audit}')
    for path in args.files:
        x,creator,_ = read(path)
        if args.export:
            args.export.mkdir()
        print(path.name)
        for key,ids,mu,status in evaluate(x,records):
            d,n = key
            print(f'{d}x{n} {mu:.15g} previous {records.get(key)} {status}')
            if args.export and status in ('submitted','AUTO'):
                y = x[ids]
                np.savetxt(args.export/f'{d}x{n}_{creator}.txt',np.r_[y.real.ravel(),y.imag.ravel()],fmt='%.17g')
                with (args.export/'changes.tsv').open('a') as out:
                    print(d,n,creator,mu,status,','.join(str(i+1) for i in ids),sep='\t',file=out)

if __name__=='__main__':
    main()
