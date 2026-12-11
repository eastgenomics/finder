# finder

Scripts to find and copy `.xlsx` files matching a list of sample identifiers.

## Scripts

### `find_and_copy_xlsx_filesystem.py`
Searches a local or network-mounted filesystem (e.g. a SAMBA share) for `.xlsx` files and copies matched files to a target directory. Optionally filters to top-level folders matching a regex pattern.

**Usage:**
```
python find_and_copy_xlsx_filesystem.py [options]
```

| Option | Default | Description |
|---|---|---|
| `--identifiers` | `identifiers.txt` | Path to the identifiers file |
| `--source` | `/mnt/share` | Root path to search (use UNC path on Windows, e.g. `\\server\sharename`) |
| `--target` | `/path/to/destination` | Destination folder |
| `--pattern` | _(none)_ | Regex for top-level folder names — omit to search all folders (e.g. `^002.*_MYE$`) |
| `--dry-run` | | Preview all matches without copying |
| `--dry-run-sample` | | Preview first 10 matches only |

On Windows, use UNC/Windows-style paths:
```
python find_and_copy_xlsx_filesystem.py --source "\\server\sharename" --target "C:\path\to\destination"
```

#### If Python opens in a new shell window instead of running in Command Prompt

On some Windows machines, running `python` from Command Prompt opens a separate Python shell (`>>>` prompt) rather than executing the script. If this happens, run the script from within that shell:

```python
import sys, runpy
sys.argv = [
    "s",
    "--source", r"\\server\sharename",
    "--target", r"C:\path\to\destination",
    "--identifiers", r"C:\path\to\identifiers.txt",
    "--dry-run",
]
runpy.run_path(r"C:\path\to\finder\find_and_copy_xlsx_filesystem.py", run_name="__main__")
```

Adjust the paths to match your environment. Remove `"--dry-run"` from `sys.argv` when you are ready to copy files. Note that `--identifiers` must be a full path when running this way, as the working directory may not be the script folder.

---

### `find_and_copy_xlsx.py` - non-functional
Searches DNAnexus projects (via the `dxpy` SDK) for `.xlsx` files matching the same identifier list, then clones matched files into a target project.

Requires `dxpy` and an active DNAnexus login (`dx login`). Configure `TARGET_PROJECT`, `TARGET_FOLDER`, and `PROJECT_REGEX` at the top of the script before running.

**Usage:**
```
python find_and_copy_xlsx.py
```

---

## Identifiers file format

A plain text file with one identifier per line, in the form `<prefix>-<lab number>`. This is the `[Specimen Identifier]` column exported from Clarity (see [Example use case](#example-use-case)):

```
SP-26201K0011
SP-26203K0033
SP-26204Z0044
```

- The prefix (everything up to and including the first `-`, here `SP-`) is discarded; the rest is the lab number, e.g. `26201K0011`.
- Blank lines are skipped. Lines with no `-`, or nothing after it (e.g. a bare `26201K0011`), are ignored and reported as `Ignored N line(s) not of the form <prefix>-<lab number>`.

## How workbooks are matched

Workbooks are named `<id>-<lab number>-<panel>-<n>-<sex>-<initials>.xlsx`, for example:

```
145700001-26201K0011-26TULIP101-5877-F-AB.xlsx
145700003-26203K0033-26TULIP101-5877-M-FG_Jane_Doe.xlsx
145700004-26204Z0044-26TULIP101-5877-M-HI.xlsx
```

The lab number is the **second** `-`-delimited segment of the filename (`26201K0011`). A workbook is copied when that segment exactly equals a lab number from the identifiers file, so each identifier in the example above matches one of these workbooks (e.g. `SP-26201K0011` matches the first).

- Matching is exact and case-sensitive.
- Only files ending in lowercase `.xlsx` are searched (`.XLSX` is not matched on case-sensitive filesystems).
- Excel lock files (`~$<name>.xlsx`, left behind while a workbook is open) are ignored and counted (`Ignored N Excel lock file(s)`).
- Matched files are copied **flat** into `--target` with their original filenames; a file of the same name already in `--target` is overwritten.
- Identifiers with no matching workbook are always listed (`N identifier(s) had NO matches:`), including in dry runs.

**Downstream use:** the target folder can be passed straight to [`augean`](https://github.com/woook/augean) as `--workbooks_path`, which reads every `.xlsx` in a single folder.

## Duplicate handling

If more than one workbook has the same lab number (in different folders/projects, or twice in the same folder), the sample is skipped and reported, and nothing is copied for it:
```
SKIP 26201K0011: found in multiple folders: ['002abc_MYE', '002xyz_MYE']
```

## Tests

```
python -m pytest
```

## Example use case

https://cuhbioinformatics.atlassian.net/browse/DI-2323?focusedCommentId=56970

Extract a list of specimens from clarity:
```
SELECT TOP 500
       [Beaker Procedure Name], 
       [Received Specimen Date Time], 
       [Specimen Identifier], 
       [Test Directory Test Code], 
       [Test Validation Status], 
       [Last Final Verify Date] 
FROM 
       [CLARITY].[dbo].[X_GO_GLH_ACTIVITY_REPORT]
WHERE 
       [Beaker Procedure Name] IN ('RARE DISEASE NGS ANALYSIS')
       AND 
       [Last Final Verify Date] IS NOT NULL
       AND 
       [Reportable Status] = 'Yes'
       AND 
       [Test Directory Test Code] != 'Research Use'
       AND 
       [Test Result] NOT LIKE 'No pathogenic%'
ORDER BY 
       [Last Final Verify Date] DESC;
```

For HaemOnc, select only the `[Specimen Identifier]` column for reported PAN HAEM-ONC samples with variants:
```
SELECT TOP 500
       [Specimen Identifier] 
FROM 
       [CLARITY].[dbo].[X_GO_GLH_ACTIVITY_REPORT]
WHERE  
       [Beaker Procedure Name] IN ('PAN HAEM-ONC NGS ANALYSIS')
       AND 
       [Last Final Verify Date] IS NOT NULL
       AND 
       [Reportable Status] = 'Yes'
       AND 
       [Test Result] NOT IN ('No reportable variants detected.', 'No reportable variants detected', 'No reportable TP53 variants detected', 'No reportable variants detected in TP53.')
ORDER BY 
       [Last Final Verify Date] DESC;
```

Save the `[Specimen Identifier]` column as `identifiers.txt`, one identifier per line (example values, anonymised):
```
SP-26301K0013
SP-26305K0019
SP-26302K0046
SP-26304K0003
SP-26301Z0028
SP-26301K0031
```

Then use the results as the input for this script:
```
import sys, runpy
sys.argv = ["s", "--source", r"Y:\Molecular Haemato-Oncology\MYELOID NGS RESULTS\RESULTS_NGS_TWIST_Haem_Onc_panel\RESULTS TWIST MYELOID RUNS\Analysed Haemonc Runs\2026", "--target",  r"M:\Regional Genetics Laboratories\Bioinformatics\temp_wook\haem", "--identifiers", r"M:\Regional Genetics Laboratories\Bioinformatics\temp\haem\identifiers.txt"]
runpy.run_path(r"M:\Regional Genetics Laboratories\Bioinformatics\temp_wook\haem\find_and_copy_xlsx_filesystem.py", run_name="__main__")
```
Which leads to something like:
```
Loaded 500 identifiers
No folder pattern specified — searching all subfolders
Copying 940897713-95346K0056-95NGSHO78-9877-F-DD-RM.xlsx (95346K0056) from 002_260107_A01295_0667_AHHMYLDRX7_MYE
Copying 940953134-95349K0014-95NGSHO78-9877-M-MDJ-LK.xlsx (95349K0014) from 002_260107_A01295_0667_AHHMYLDRX7_MYE
...
```

