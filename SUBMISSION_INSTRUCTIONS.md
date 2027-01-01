# Submit a complex projective packing

Submissions are public. GitHub hosts the archive, performs numerical checks and prepares proposed updates. A maintainer reviews each record. The browser checker is optional and works locally on your device.

## For contributors and AI assistants

1. Start from the latest main branch of [Game of Sloanes](https://github.com/gnikylime/GameofSloanes). Fork the repository if needed. Use a new branch. Obtain the contributor’s permission before publishing.
2. Add 1–10 new text files of distinct sizes directly to `SubmittedPackings/`. Leave the README, current records, scripts and workflows untouched. Use a separate pull request for each claim of optimality.
3. Optionally run the local check below. Open a pull request targeting main with the fields below in its description. A human can also upload through GitHub’s file interface and propose a change.
4. **Read the bot’s comment for your result.** GitHub may show “Expected” or “Pending” for `audit` and disable the merge button on your upload. This is intentional. Do not wait for this check, merge the upload, or resubmit because of it. If you uploaded elsewhere, move the files into `SubmittedPackings/` and undo any edits to published records. See the audit summary for instructions. Correct the description or push revised files to retry.
5. For an improvement, the maintainer reviews and merges only the separate generated leaderboard draft. After GitHub Pages publishes the update, the bot posts a leaderboard link and closes the unchanged original submission. If you revised the files or description, it stays open for review. If there is no improvement, close the submission or revise it.

## File format

Name each file `dxn_init.txt`, e.g. `5x85_BGMPV.txt`. Here d is the dimension, n the number of vectors and init the creator label of three to five ASCII letters. Case is preserved. Older records may have other labels.

Supply exactly 2dn finite numbers, one per line, in decimal or scientific notation. Write the d real components of the first vector, then the second, through the last. Follow with the imaginary components in the same order. Include all zeros. Each vector must have norm one within 10⁻⁸.

For a complex NumPy array Phi with vectors as columns, the following writes a file in the required order. Replace ABC with your own label.

```python
import numpy as np
d, n = Phi.shape
assert np.all(np.abs(np.linalg.norm(Phi, axis=0) - 1) <= 1e-8)
entries = np.r_[Phi.real.ravel(order="F"), Phi.imag.ravel(order="F")]
np.savetxt(f"SubmittedPackings/{d}x{n}_ABC.txt", entries, fmt="%.17g")
```

Automatic checks cover existing records with d ≥ 2 and n ≥ d+2. Use at most ten files of distinct sizes per request, each at most 2 MB, n ≤ 512 and dn ≤ 50,000. For new sizes or larger submissions contact the maintainers about manual review. Provide evidence of optimality for sporadic entries.

## Pull request description

Use the template below as plain text. Leave unused links blank. Use one set of links for the entire request.

```text
Claim: ordinary
Paper:
GitHub/minmaxarena.com:
Additional note:
```

- Choose `ordinary`, `conjectural` (△), `proposed` (◇) or `proven` (○). Every optimality claim requires an explanatory paper. Include the relevant theorem or section in the text below the fields.
- Use ◇ for a publicly available proposed proof pending verification. For ○, provide a peer-reviewed journal publication or a Lean verification. Include the journal citation or a link to the Lean code and checking instructions below the fields. A maintainer reviews the evidence. AI involvement does not determine the symbol.
- For ordinary records, either link, both or neither may be supplied. Use HTTPS only.
- `Paper` accepts an arXiv abstract, DOI or Zenodo record page for an explanatory paper, e.g. `https://zenodo.org/records/24783190`. Use the numeric record page without a filename, query or fragment. A Zenodo posting alone does not establish peer review or Lean verification.
- `GitHub/minmaxarena.com` accepts one GitHub repository or the MinMax Arena complex packing [problem page](https://minmaxarena.com/en/problems/complex-projective-packing). Prefer the specific instance, e.g. `https://minmaxarena.com/en/problems/complex-projective-packing/p61-d4-n11-v1`. The older `GitHub` label still works. Use only one label.
- `Additional note` is optional. Leave it blank or omit it. To add a public credit to **Creator labels**, enter a name and any AI tool used, e.g. `N. Sloane using GrassmannPT`. Use one plain-text line of at most 100 characters, without links or markup. The note applies to the winning creator label in this request. Submit different labels separately when providing notes. Existing credits and links are preserved.
- Each creator label has one note. Leave the field blank to keep the existing note or repeat it exactly. If the note conflicts, the bot quotes the existing note. Use it or choose a different label. Adding a first note to an established label requires maintainer review.
- The first accepted submission for a new label associates it with the submitter’s GitHub account. If you submit on someone else’s behalf, explain your permission below the template. The draft flags a different account for maintainer review, even when the note is blank. The original association stays in place.
- AUTO, ETF, MUB, SIC, Lev and orth are reserved in all capitalizations.
- The checker validates link formats locally. It does not visit the links or download their contents.
- Only the submitted size receives the requested symbol after review. Derived records list AUTO in the Creator column. The filename and history retain the original creator label, and Notes retains any source links.

## Optional local check

From the repository root with Python 3.12 and NumPy installed, run the following with your actual filename.

```bash
python engine/packings.py . SubmittedPackings/5x85_BGMPV.txt --audit /tmp/packing-audit.csv
```

Coherence is the largest absolute inner product between distinct normalized vectors. A new value must be at least 10⁻⁸ below the previous full-precision value. Display rounding does not decide a win. Near-threshold results may require precision review.

Only regular sizes (2 ≤ d ≤ 7 and d + 2 ≤ n ≤ 49) receive AUTO testing. After each win the engine tests the best single-vector deletion if the next smaller record exists within this range. It stops at the first loss or gap. Sporadic packings such as 16×80 compete only at their submitted size. In batches, larger entries are processed first and later comparisons use the updated board. A preliminary browser comparison evaluates one file against the published snapshot.
