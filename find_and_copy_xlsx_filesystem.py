import re
import shutil
import argparse
from pathlib import Path
from collections import defaultdict

# --- Configuration defaults ---
DEFAULT_IDENTIFIERS_FILE = "identifiers.txt"
DEFAULT_SHARE_ROOT       = "/mnt/share"          # or r"\\server\sharename" on Windows
DEFAULT_TARGET_FOLDER    = "/path/to/destination"
# ------------------------------


def parse_identifiers(lines):
    """Return (identifiers, ignored_lines) from an identifiers file.

    Each line is "<prefix>-<lab number>", e.g. "SP-26301K0013" from the Clarity
    [Specimen Identifier] column. The prefix is discarded and everything after
    the first "-" is kept (here "26301K0013"). Blank lines are skipped; lines
    with no "-" (or nothing after it) are returned in ignored_lines.
    """
    identifiers = set()
    ignored = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        parts = line.split("-", 1)
        if len(parts) == 2 and parts[1]:
            identifiers.add(parts[1])
        else:
            ignored.append(line)
    return identifiers, ignored


def sample_code_from_stem(stem):
    """Return the lab number from a workbook filename stem, or None.

    Workbooks are named "<id>-<lab number>-<panel>-<n>-<sex>-<initials>", e.g.
    "145700001-26201K0011-26TULIP101-5877-F-AB", so the lab number is the
    second "-"-delimited segment ("26201K0011").
    """
    parts = stem.split("-")
    if len(parts) < 2 or not parts[1]:
        return None
    return parts[1]


def find_matches(share_root, search_roots, identifiers):
    """Return ({sample_code: [hit, ...]}, lock_file_count) for .xlsx files.

    Searches each folder in search_roots recursively. Excel lock files
    ("~$<name>.xlsx", created while a workbook is open) are skipped and counted:
    they share the real workbook's name and are not valid workbooks.
    """
    matches_by_sample = defaultdict(list)
    lock_files = 0
    for folder in search_roots:
        for filepath in folder.rglob("*.xlsx"):      # recurse into subfolders
            if filepath.name.startswith("~$"):
                lock_files += 1
                continue

            sample_code = sample_code_from_stem(filepath.stem)   # stem strips .xlsx
            if sample_code in identifiers:
                # Use the immediate child of share_root as the folder label
                rel_parts = filepath.relative_to(share_root).parts
                folder_label = rel_parts[0] if len(rel_parts) > 1 else share_root.name
                matches_by_sample[sample_code].append({
                    "path":        filepath,
                    "folder_name": folder_label,
                })
    return matches_by_sample, lock_files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--identifiers", default=DEFAULT_IDENTIFIERS_FILE,
                        help="Path to identifiers file (default: identifiers.txt)")
    parser.add_argument("--source", default=DEFAULT_SHARE_ROOT,
                        help="Root path to search for xlsx files")
    parser.add_argument("--target", default=DEFAULT_TARGET_FOLDER,
                        help="Destination folder for copied files")
    parser.add_argument("--pattern", default=None,
                        help="Regex pattern for top-level folder names (omit to search all folders)")
    parser.add_argument("--dry-run", action="store_true", help="Preview all matches without copying any files")
    parser.add_argument("--dry-run-sample", action="store_true", help="Preview first 10 matches without copying any files")
    args = parser.parse_args()

    share_root    = Path(args.source)
    target_folder = Path(args.target)
    folder_regex  = re.compile(args.pattern) if args.pattern else None

    if args.dry_run:
        print("*** DRY RUN — no files will be copied ***\n")
    if args.dry_run_sample:
        print("*** DRY RUN SAMPLE — previewing first 10 matches only, no files will be copied ***\n")

    try:
        with open(args.identifiers) as f:
            identifiers, ignored = parse_identifiers(f)
    except FileNotFoundError:
        print(f"Error: identifiers file not found: {args.identifiers}")
        return

    print(f"Loaded {len(identifiers)} identifiers")
    if ignored:
        print(f"Ignored {len(ignored)} line(s) not of the form <prefix>-<lab number> "
              f"(e.g. SP-26301K0013): "
              f"{ignored[:5]}{' ...' if len(ignored) > 5 else ''}")

    # Find top-level folders to search
    if folder_regex:
        search_roots = [
            d for d in share_root.iterdir()
            if d.is_dir() and folder_regex.match(d.name)
        ]
        print(f"Found {len(search_roots)} matching folders: "
              f"{[d.name for d in search_roots]}")
    else:
        search_roots = [share_root]
        print("No folder pattern specified — searching all subfolders")

    # Collect all matches, grouped by sample_code
    matches_by_sample, lock_files = find_matches(share_root, search_roots, identifiers)
    if lock_files:
        print(f"Ignored {lock_files} Excel lock file(s) (~$*.xlsx)")

    # Report and copy, skipping duplicates
    dry_run = args.dry_run or args.dry_run_sample
    if not dry_run:
        target_folder.mkdir(parents=True, exist_ok=True)

    # Always report missing identifiers, regardless of dry-run mode
    found = set(matches_by_sample.keys())
    missing = identifiers - found
    if missing:
        print(f"\n{len(missing)} identifier(s) had NO matches:")
        for m in sorted(missing):
            print(f"  {m}")
    else:
        print("\nAll identifiers matched at least one file.")

    copied = 0
    for sample_code, hits in matches_by_sample.items():
        if args.dry_run_sample and copied >= 10:
            break

        if len(hits) > 1:
            folders = [h["folder_name"] for h in hits]
            print(f"SKIP {sample_code}: found in multiple folders: {folders}")
            continue

        item = hits[0]
        dest = target_folder / item["path"].name
        if dry_run:
            print(f"WOULD COPY {item['path'].name} ({sample_code}) from {item['folder_name']} -> {dest}")
        else:
            print(f"Copying {item['path'].name} ({sample_code}) from {item['folder_name']}")
            shutil.copy2(item["path"], dest)
        copied += 1

    print("Done.")


if __name__ == "__main__":
    main()
