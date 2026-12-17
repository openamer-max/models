"""Upload E2 (Adapter + GGUF) nach HuggingFace openamer-max/openamer-max-ultra-e2."""
import sys
from huggingface_hub import HfApi

REPO = "openamer-max/openamer-max-ultra-e2"
BASE = r"C:\Users\amer7\openamer-train"
ADAPTER = BASE + r"\kaggle_max\out_e2_log\ckpt_ep1"
Q4 = BASE + r"\openamer-max-ultra-e2.q4km.gguf"

api = HfApi()
api.create_repo(REPO, repo_type="model", exist_ok=True, private=False)
print("REPO OK", flush=True)

what = sys.argv[1] if len(sys.argv) > 1 else "adapter"

if what in ("adapter", "all"):
    api.upload_folder(
        folder_path=ADAPTER, repo_id=REPO, path_in_repo="adapter",
        commit_message="Add E2 LoRA adapter (r=32 alpha=64, 448 modules)",
    )
    print("ADAPTER OK", flush=True)

if what in ("q4", "all"):
    api.upload_file(
        path_or_fileobj=Q4, repo_id=REPO, path_in_repo="openamer-max-ultra-e2-Q4_K_M.gguf",
        commit_message="Add E2 Q4_K_M GGUF (19.85 GB, 4.85 BPW)",
    )
    print("Q4 OK", flush=True)

print("UPLOAD-STATUS=0", flush=True)
