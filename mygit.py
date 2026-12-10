"""mygit.py — A real Git implementation in ~140 lines of pure Python stdlib.

Builds native `.git/objects/` (SHA-1 + zlib), binary tree entries, commit objects,
and branch refs that the REAL `git log`, `git show`, and `git fsck --full` read cleanly.
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
import zlib
from pathlib import Path

GIT_DIR = Path(".git")


def init_repo() -> None:
    """Create a minimal valid .git directory with HEAD pointing to refs/heads/main."""
    for sub in ("objects", "refs/heads"):
        (GIT_DIR / sub).mkdir(parents=True, exist_ok=True)
    (GIT_DIR / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    print(f"Initialized empty mygit repository in {GIT_DIR.resolve()}")


def hash_object(data: bytes, obj_type: str = "blob", write: bool = True) -> str:
    """Store any Git object: header '<type> <len>\\0' + data -> SHA-1 -> zlib compress."""
    header = f"{obj_type} {len(data)}\0".encode("ascii")
    store = header + data
    sha1 = hashlib.sha1(store).hexdigest()
    if write:
        obj_dir = GIT_DIR / "objects" / sha1[:2]
        obj_path = obj_dir / sha1[2:]
        if not obj_path.exists():
            obj_dir.mkdir(parents=True, exist_ok=True)
            obj_path.write_bytes(zlib.compress(store))
    return sha1


def read_object(sha1: str) -> tuple[str, bytes]:
    """Decompress .git/objects/<aa>/<bb...> and split '<type> <size>\\0<payload>'."""
    raw = zlib.decompress((GIT_DIR / "objects" / sha1[:2] / sha1[2:]).read_bytes())
    nul = raw.index(b"\0")
    obj_type = raw[:nul].decode("ascii").split()[0]
    return obj_type, raw[nul + 1 :]


def write_tree(directory: Path = Path(".")) -> str:
    """Recursively hash files as blobs and serialize sorted binary Git tree entries."""
    entries: list[tuple[str, bytes]] = []
    for entry in sorted(directory.iterdir(), key=lambda p: p.name):
        if entry.name == ".git" or entry.name.startswith("__pycache__"):
            continue
        if entry.is_file():
            sha1 = hash_object(entry.read_bytes(), obj_type="blob", write=True)
            mode = b"100644"
            sort_key = entry.name
        elif entry.is_dir():
            sha1 = write_tree(entry)
            mode = b"40000"
            sort_key = entry.name + "/"
        else:
            continue
        # Binary tree format: "<mode> <name>\0<20-byte raw SHA-1>"
        record = mode + b" " + entry.name.encode("utf-8") + b"\0" + bytes.fromhex(sha1)
        entries.append((sort_key, record))

    entries.sort(key=lambda item: item[0])
    return hash_object(b"".join(rec for _, rec in entries), obj_type="tree", write=True)


def get_head_commit() -> str | None:
    """Resolve HEAD -> refs/heads/main -> 40-char commit SHA-1 (if any)."""
    head_txt = (GIT_DIR / "HEAD").read_text(encoding="utf-8").strip()
    if head_txt.startswith("ref: "):
        ref_path = GIT_DIR / head_txt[5:]
        return ref_path.read_text(encoding="utf-8").strip() if ref_path.exists() else None
    return head_txt or None


def commit_tree(tree_sha: str, message: str, author: str = "EmbracingLowLevel <dev@embracinglowlevel.com>") -> str:
    """Create a commit object pointing to tree_sha (+ optional parent) and advance HEAD branch."""
    parent = get_head_commit()
    ts = int(time.time())
    lines = [f"tree {tree_sha}"]
    if parent:
        lines.append(f"parent {parent}")
    lines.append(f"author {author} {ts} +0000")
    lines.append(f"committer {author} {ts} +0000")
    lines.append("")
    lines.append(message.strip() + "\n")

    commit_sha = hash_object("\n".join(lines).encode("utf-8"), obj_type="commit", write=True)
    head_txt = (GIT_DIR / "HEAD").read_text(encoding="utf-8").strip()
    if head_txt.startswith("ref: "):
        ref_path = GIT_DIR / head_txt[5:]
        ref_path.parent.mkdir(parents=True, exist_ok=True)
        ref_path.write_text(commit_sha + "\n", encoding="utf-8")
    return commit_sha


def log_commits() -> None:
    """Walk parent pointers from HEAD back to the root commit."""
    sha = get_head_commit()
    while sha:
        obj_type, body = read_object(sha)
        assert obj_type == "commit"
        text = body.decode("utf-8")
        header_part, _, msg = text.partition("\n\n")
        parent = None
        for line in header_part.splitlines():
            if line.startswith("parent "):
                parent = line.split()[1]
        print(f"commit {sha}\n    {msg.strip()}\n")
        sha = parent


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        sys.exit("Usage: python mygit.py [init | hash-object <file> | cat-file <sha> | write-tree | commit <msg> | log]")
    cmd = argv[1]
    if cmd == "init":
        init_repo()
    elif cmd == "hash-object":
        sha = hash_object(Path(argv[2]).read_bytes(), "blob", write=True)
        print(sha)
    elif cmd == "cat-file":
        obj_type, payload = read_object(argv[2])
        print(f"[{obj_type}, {len(payload)} bytes]")
        sys.stdout.buffer.write(payload)
    elif cmd == "write-tree":
        print(write_tree())
    elif cmd == "commit":
        tree_sha = write_tree()
        sha = commit_tree(tree_sha, argv[2])
        print(f"[main {sha[:7]}] {argv[2]}")
    elif cmd == "log":
        log_commits()
    else:
        sys.exit(f"Unknown command: {cmd}")


if __name__ == "__main__":
    main(sys.argv)
