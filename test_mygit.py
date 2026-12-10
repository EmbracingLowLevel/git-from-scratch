"""End-to-end verification: create a repo purely with mygit.py and validate with the REAL `git` binary."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent
MYGIT = REPO_DIR / "mygit.py"


def run(cmd: list[str], cwd: Path) -> str:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True)
    return (proc.stdout + proc.stderr).strip()


def run_demo_and_verify(save_json: Path | None = None) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="mygit_demo_"))
    try:
        py = sys.executable

        # 1. Initialize repo purely with mygit.py
        out_init = run([py, str(MYGIT), "init"], cwd=tmp)

        # 2. Write two files & create Commit #1 purely with mygit.py
        (tmp / "hello.txt").write_text("Git does not store diffs.\n", encoding="utf-8")
        (tmp / "src").mkdir()
        (tmp / "src" / "app.py").write_text('print("hello from mygit")\n', encoding="utf-8")

        blob_sha = run([py, str(MYGIT), "hash-object", "hello.txt"], cwd=tmp)
        tree1_sha = run([py, str(MYGIT), "write-tree"], cwd=tmp)
        out_c1 = run([py, str(MYGIT), "commit", "Initial commit via mygit.py"], cwd=tmp)

        # Verify deduplication: identical file gets the EXACT same SHA-1 blob!
        (tmp / "copy.txt").write_text("Git does not store diffs.\n", encoding="utf-8")
        dup_sha = run([py, str(MYGIT), "hash-object", "copy.txt"], cwd=tmp)
        assert dup_sha == blob_sha, f"Content-addressed dedup failed: {dup_sha} != {blob_sha}"
        (tmp / "copy.txt").unlink()

        # 3. Edit hello.txt & create Commit #2 purely with mygit.py
        (tmp / "hello.txt").write_text("Git does not store diffs.\nIt stores SHA-1 snapshots!\n", encoding="utf-8")
        out_c2 = run([py, str(MYGIT), "commit", "Add snapshot explanation"], cwd=tmp)

        # 4. Run REAL Git binary commands on our hand-built .git directory!
        real_git_log = run(["git", "log", "--stat"], cwd=tmp)
        real_git_fsck = run(["git", "fsck", "--full"], cwd=tmp)
        real_cat_blob = run(["git", "cat-file", "-p", blob_sha], cwd=tmp)
        real_cat_tree = run(["git", "cat-file", "-p", tree1_sha], cwd=tmp)
        head_sha = (tmp / ".git" / "refs" / "heads" / "main").read_text(encoding="utf-8").strip()
        real_cat_commit = run(["git", "cat-file", "-p", head_sha], cwd=tmp)

        # Count raw objects in .git/objects
        obj_files = sorted(
            str(p.relative_to(tmp / ".git" / "objects")).replace("\\", "/")
            for p in (tmp / ".git" / "objects").rglob("*")
            if p.is_file()
        )
        raw_blob_path = tmp / ".git" / "objects" / blob_sha[:2] / blob_sha[2:]
        raw_compressed_bytes = len(raw_blob_path.read_bytes())

        assert "Initial commit via mygit.py" in real_git_log
        assert "Add snapshot explanation" in real_git_log
        assert "error" not in real_git_fsck.lower() and "corrupt" not in real_git_fsck.lower()
        assert real_cat_blob == "Git does not store diffs."
        assert "100644 blob" in real_cat_tree and "040000 tree" in real_cat_tree

        summary = {
            "mygit_lines": len(MYGIT.read_text(encoding="utf-8").splitlines()),
            "blob_sha": blob_sha,
            "dup_sha_identical": dup_sha == blob_sha,
            "raw_compressed_bytes": raw_compressed_bytes,
            "tree1_sha": tree1_sha,
            "head_commit_sha": head_sha,
            "commit1_out": out_c1,
            "commit2_out": out_c2,
            "object_count": len(obj_files),
            "object_paths": obj_files,
            "real_git_log": real_git_log,
            "real_git_fsck": real_git_fsck,
            "real_cat_tree": real_cat_tree,
            "real_cat_commit": real_cat_commit,
        }
        if save_json:
            save_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"ALL MYGIT + REAL GIT NATIVE CHECKS PASSED ({summary['mygit_lines']} lines, {len(obj_files)} objects, git fsck clean!)")
        print("\n--- REAL `git log --stat` ON MYGIT REPO ---")
        print(real_git_log)
        print("\n--- REAL `git cat-file -p <tree>` ---")
        print(real_cat_tree)
        print("\n--- REAL `git cat-file -p HEAD` ---")
        print(real_cat_commit)
        print("\n--- REAL `git fsck --full` ---")
        print(real_git_fsck or "(0 errors, 0 warnings)")
        return summary
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    out_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    run_demo_and_verify(save_json=out_arg)
