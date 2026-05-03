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
            identifiers = set()
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split("-", 1)
                if len(parts) == 2:
                    identifiers.add(parts[1])
    except FileNotFoundError:
        print(f"Error: identifiers file not found: {args.identifiers}")
        return

    print(f"Loaded {len(identifiers)} identifiers")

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
    matches_by_sample = defaultdict(list)

    for folder in search_roots:
        for filepath in folder.rglob("*.xlsx"):      # recurse into subfolders
            parts = filepath.stem.split("-", 1)      # stem strips .xlsx
            if len(parts) < 2:
                continue

            sample_code = parts[1]
            if sample_code in identifiers:
                # Use the immediate child of share_root as the folder label
                rel_parts = filepath.relative_to(share_root).parts
                folder_label = rel_parts[0] if len(rel_parts) > 1 else share_root.name
                matches_by_sample[sample_code].append({
                    "path":        filepath,
                    "folder_name": folder_label,
                })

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
