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

---

### `find_and_copy_xlsx.py`
Searches DNAnexus projects (via the `dxpy` SDK) for `.xlsx` files matching the same identifier list, then clones matched files into a target project.

Requires `dxpy` and an active DNAnexus login (`dx login`). Configure `TARGET_PROJECT`, `TARGET_FOLDER`, and `PROJECT_REGEX` at the top of the script before running.

**Usage:**
```
python find_and_copy_xlsx.py
```

---

## Identifiers file format

A plain text file with one identifier per line. The sample code is extracted as the second `-`-delimited segment:

```
BATCH01-SAMPLECODE-extra
```

Lines without a `-` are ignored.

## Duplicate handling

If the same sample code appears in more than one folder/project, it is skipped and reported:
```
SKIP SAMPLECODE: found in multiple folders: ['002abc_MYE', '002xyz_MYE']
```
