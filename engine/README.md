# Game of Sloanes • stage 1
Python 3.10+ and NumPy. From this directory, replace REPO with the path to a checkout containing README.md and CurrentBestPackings.

    python3 -m pip install numpy
    python3 test_packings.py REPO
    python3 packings.py REPO
    python3 packings.py REPO /path/to/3x8_ABC.txt --export preview

The first script checks published values and independently tries all deletions. The second writes audit.csv in the working directory (overwriting that report). The last command also creates a fresh directory with winning files and changes.tsv (dimension, count, creator, coherence, status, retained one-based original column indices). Multiple paths without --export are independent previews against the same baseline. No repository writes are required. Check the match column before relying on a changed baseline.

Each input has 2dn decimal lines, real vectors followed by imaginary vectors. New files require three to five ASCII letters, d >= 2, n >= d+2, and absolute norm error <= 1e-8. Legacy names and nonzero unnormalized vectors are supported in the baseline. All vectors are normalized for computation. Scores use double precision before display rounding. Borderline improvements within floating-point error of 1e-8 merit manual verification.

After each win, try deleting either endpoint of a maximizing pair. Any other deletion leaves that pair intact. If no deletion lowers the maximum, drop the last vector. For tied strict reductions choose the first endpoint encountered. This is greedy, with no search across later ties. Stop at the first loss, missing record or table boundary. Missing records need review. No claim of optimality is inferred.

## Snapshot e43ad02ab7830cb7d0352d9e415c99f7f2014077
296/296 published coherences match. All 296 deletion minima agree with exhaustive search. 14 packings improve by at least 1e-8 on deletion, including zero of the 61 AUTO files. No existing smaller record is beaten. Six legacy files have been normalized and the 5x85_BGMPV.txt link corrected in the accompanying repository update. Lower bounds, paper claims, the submission website and publication workflow are outside this numerical check.
