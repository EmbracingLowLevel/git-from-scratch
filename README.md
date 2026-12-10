# Build Your Own Git From Scratch (144 Lines of Pure Python)

A working, zero-dependency Git implementation built from first principles for the **EmbracingLowLevel** YouTube deep dive — using only Python's standard library (`hashlib`, `zlib`, `pathlib`).

Every `.git/objects/` file, binary tree record, commit object, and branch pointer produced by `mygit.py` is **100% natively readable by the real `git` binary** (`git log --stat`, `git cat-file -p`, `git fsck --full` → 0 errors).

## What You Build

1. **`init`** — Creates `.git/objects`, `.git/refs/heads`, and `.git/HEAD` (`ref: refs/heads/main`).
2. **`hash-object`** — Formats `<type> <len>\0<bytes>`, hashes with SHA-1, compresses with `zlib`, writes `.git/objects/<aa>/<bb...>`.
3. **`write-tree`** — Recursively hashes files as blobs and serializes sorted binary tree entries (`<mode> <name>\0<20-byte raw SHA-1>`).
4. **`commit`** — Links `tree`, `parent`, `author`, and message into a commit object and atomically moves `refs/heads/main`.
5. **`log` & `cat-file`** — Walks the Merkle DAG of parent commit hashes back to the root commit.

## Quickstart (Zero Dependencies)

```bash
# Run end-to-end verification against the REAL git binary (git log --stat + git fsck --full)
python test_mygit.py

# Or try it interactively in a fresh folder:
mkdir demo && cd demo
python ../mygit.py init
echo "Git does not store diffs." > hello.txt
python ../mygit.py commit "Initial commit"
git log --stat
git fsck --full
```

## Architecture (Merkle DAG, Not Diffs)

```text
HEAD -> refs/heads/main -> Commit (5f159eb)
                              ├── parent -> Commit (70f147a)
                              └── tree   -> Tree (6c2b25b)
                                              ├── 100644 blob -> hello.txt
                                              └── 040000 tree -> src/ -> app.py
```
