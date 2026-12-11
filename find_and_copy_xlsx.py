# --- NON-FUNCTIONAL ---

import re
import dxpy
from collections import defaultdict

# --- Configuration ---
IDENTIFIERS_FILE = "identifiers.txt"
TARGET_PROJECT   = "project-xxxxxxxxxxxx"
TARGET_FOLDER    = "/"
PROJECT_REGEX    = re.compile(r"^002.*_MYE$")
# ---------------------

with open(IDENTIFIERS_FILE) as f:
    identifiers = {
        line.strip().split("-", 1)[1]
        for line in f
        if line.strip()
    }

print(f"Loaded {len(identifiers)} identifiers")

matching_projects = [
    p for p in dxpy.find_projects(describe=True)
    if PROJECT_REGEX.match(p["describe"]["name"])
]

print(f"Found {len(matching_projects)} matching projects: "
      f"{[p['describe']['name'] for p in matching_projects]}")

# Collect all matches, grouped by sample_code
matches_by_sample = defaultdict(list)

for project in matching_projects:
    proj_id   = project["id"]
    proj_name = project["describe"]["name"]

    for result in dxpy.find_data_objects(
        classname="file",
        name="*.xlsx",
        name_mode="glob",
        project=proj_id,
        describe=True,
    ):
        filename = result["describe"]["name"]
        if filename.startswith("~$"):                 # Excel lock file
            continue
        # <id>-<lab number>-<panel>-...: the lab number is the second segment
        parts = filename.rsplit(".", 1)[0].split("-")
        if len(parts) < 2:
            continue

        sample_code = parts[1]
        if sample_code in identifiers:
            matches_by_sample[sample_code].append({
                "file_id":      result["id"],
                "project_id":   proj_id,
                "project_name": proj_name,
                "filename":     filename,
            })

# Report and copy, skipping duplicates
for sample_code, hits in matches_by_sample.items():
    if len(hits) > 1:
        projects = [h["project_name"] for h in hits]
        print(f"SKIP {sample_code}: found in multiple projects: {projects}")
        continue

    item = hits[0]
    print(f"Copying {item['filename']} ({sample_code}) from {item['project_name']}")
    dxpy.DXFile(item["file_id"], project=item["project_id"]).clone(
        TARGET_PROJECT, folder=TARGET_FOLDER
    )

found = set(matches_by_sample.keys())
missing = identifiers - found
if missing:
    print(f"\n{len(missing)} identifier(s) had NO matches:")
    for m in sorted(missing):
        print(f"  {m}")
else:
    print("\nAll identifiers matched at least one file.")

print("Done.")
