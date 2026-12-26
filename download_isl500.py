
from huggingface_hub import HfApi, hf_hub_download
from pathlib import Path, PurePosixPath
import csv

REPO_ID = "ISL500/ISL-DATA"
REPO_TYPE = "dataset"

OUTPUT_DIR = Path("data/isl500")

signs = [
    "Hello__session101__clip021",
    "Thankyou__session238__clip001",
    "Please__session128__clip002",
    "Yes__session105__clip014",
    "No__session61__clip000",
    "Help__session91__clip025",
    "I__session3__clip019",
    "You__session225__clip027",
    "Water__session234__clip021",
    "Food__session108__clip023",
    "House__session164__clip000",
    "School__session242__clip012",
    "Go__session99__clip013",
    "Eat__session64__clip025",
    "Drink__session201__clip002",
    "Mother__session102__clip021",
    "Father__session123__clip000",
    "Good__session80__clip001",
    "Goodmorning__session168__clip027",
    "Goodnight__session84__clip005",
]

print("Connecting to Hugging Face...")
api = HfApi()

print("Reading repository file listing...")
repo_files = api.list_repo_files(
    repo_id=REPO_ID,
    repo_type=REPO_TYPE
)

selected_files = []

for stem in signs:
    matches = [
        path for path in repo_files
        if PurePosixPath(path).stem == stem
        and PurePosixPath(path).suffix.lower()
        in {".h5", ".npy", ".mp4"}
    ]

    selected_files.extend(matches)

selected_files = sorted(set(selected_files))

print(f"\nFiles selected: {len(selected_files)}")

if len(selected_files) != 45:
    raise RuntimeError(
        f"Expected 45 files, found {len(selected_files)}. "
        "Check the repository listing before downloading."
    )

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

manifest = []

for index, remote_path in enumerate(selected_files, start=1):
    print(
        f"\n[{index}/{len(selected_files)}] "
        f"Downloading {remote_path}"
    )

    local_path = hf_hub_download(
        repo_id=REPO_ID,
        filename=remote_path,
        repo_type=REPO_TYPE,
        local_dir=str(OUTPUT_DIR)
    )

    manifest.append({
    "filename": PurePosixPath(remote_path).name,
    "remote_path": remote_path,
    "local_path": remote_path,
    "status": "downloaded"
})

manifest_path = OUTPUT_DIR / "download_manifest.csv"

with manifest_path.open(
    "w", newline="", encoding="utf-8"
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "filename",
            "remote_path",
            "local_path",
            "status"
        ]
    )
    writer.writeheader()
    writer.writerows(manifest)

print("\nDOWNLOAD COMPLETED")
print(f"Files downloaded: {len(manifest)}")
print(f"Dataset location: {OUTPUT_DIR.resolve()}")
print(f"Manifest: {manifest_path.resolve()}")
