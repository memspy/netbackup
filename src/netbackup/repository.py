import threading
from dataclasses import dataclass
from pathlib import Path

from git import Actor, GitCommandError, InvalidGitRepositoryError, Repo


@dataclass(frozen=True, slots=True)
class SaveResult:
    changed: bool
    initial: bool
    commit: str | None
    diff: str
    added: int
    removed: int


def _count_changes(diff: str) -> tuple[int, int]:
    added = removed = 0
    in_hunk = False
    for line in diff.splitlines():
        if line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line.startswith("+"):
            added += 1
        elif in_hunk and line.startswith("-"):
            removed += 1
    return added, removed


class ConfigRepository:
    CONFIG_DIR = "configs"

    def __init__(self, root: Path, author_name: str, author_email: str) -> None:
        root.mkdir(parents=True, exist_ok=True)
        try:
            self._repo = Repo(root)
        except InvalidGitRepositoryError:
            self._repo = Repo.init(root)
        self._root = root
        self._actor = Actor(author_name, author_email)
        self._lock = threading.Lock()

    def save(self, device: str, text: str) -> SaveResult:
        relative = f"{self.CONFIG_DIR}/{device}.cfg"
        with self._lock:
            target = self._root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
            self._repo.git.add("--", relative)
            diff = self._repo.git.diff("--cached", "--unified=3", "--", relative)
            if not diff:
                return SaveResult(False, False, None, "", 0, 0)
            initial = not self._in_head(relative)
            message = f"{device}: {'initial backup' if initial else 'configuration changed'}"
            commit = self._repo.index.commit(message, author=self._actor, committer=self._actor)
            added, removed = _count_changes(diff)
            return SaveResult(True, initial, commit.hexsha[:8], diff, added, removed)

    def _in_head(self, relative: str) -> bool:
        try:
            self._repo.git.cat_file("-e", f"HEAD:{relative}")
        except GitCommandError:
            return False
        return True
