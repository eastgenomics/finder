import re
import shutil
import argparse
from pathlib import Path
from collections import defaultdict

# --- Configuration defaults ---
DEFAULT_IDENTIFIERS_FILE = "identifiers.txt"
DEFAULT_SHARE_ROOT       = "/mnt/share"          # or r"\\server\sharename" on Windows
DEFAULT_FOLDER_REGEX     = r"^002.*_MYE$"        # matches top-level folders to search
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
    parser.add_argument("--pattern", default=DEFAULT_FOLDER_REGEX,
                        help="Regex pattern for top-level folder names")
    parser.add_argument("--dry-run", action="store_true", help="Preview all matches without copying any files")
    parser.add_argument("--dry-run-sample", action="store_true", help="Preview first 10 matches without copying any files")
    args = parser.parse_args()

    share_root    = Path(args.source)
    target_folder = Path(args.target)
    folder_regex  = re.compile(args.pattern)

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

    # Find top-level folders matching the regex
    matching_folders = [
        d for d in share_root.iterdir()
        if d.is_dir() and folder_regex.match(d.name)
    ]

    print(f"Found {len(matching_folders)} matching folders: "
          f"{[d.name for d in matching_folders]}")

    # Collect all matches, grouped by sample_code
    matches_by_sample = defaultdict(list)

    for folder in matching_folders:
        for filepath in folder.rglob("*.xlsx"):      # recurse into subfolders
            parts = filepath.stem.split("-")         # stem strips .xlsx
            if len(parts) < 2:
                continue

            sample_code = parts[1]
            if sample_code in identifiers:
                matches_by_sample[sample_code].append({
                    "path":        filepath,
                    "folder_name": folder.name,
                })

    # Report and copy, skipping duplicates
    dry_run = args.dry_run or args.dry_run_sample
    if not dry_run:
        target_folder.mkdir(parents=True, exist_ok=True)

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
