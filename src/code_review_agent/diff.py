"""Unified diff parsing helpers."""
from __future__ import annotations

from dataclasses import dataclass

from unidiff import PatchSet


@dataclass
class ChangedLine:
    file: str
    new_line: int
    content: str


def parse_diff(diff_text: str) -> list[ChangedLine]:
    """Return added lines across all files in the diff, with new-file line numbers."""
    patch = PatchSet(diff_text)
    out: list[ChangedLine] = []
    for pfile in patch:
        path = pfile.target_file
        if path.startswith("b/"):
            path = path[2:]
        for hunk in pfile:
            for line in hunk:
                if line.is_added and line.target_line_no is not None:
                    out.append(
                        ChangedLine(
                            file=path,
                            new_line=line.target_line_no,
                            content=line.value.rstrip("\n"),
                        )
                    )
    return out


def changed_files(diff_text: str) -> list[str]:
    patch = PatchSet(diff_text)
    files: list[str] = []
    for pfile in patch:
        path = pfile.target_file
        if path.startswith("b/"):
            path = path[2:]
        if path != "/dev/null":
            files.append(path)
    return files


def valid_lines_map(diff_text: str) -> dict[str, set[int]]:
    """Map file -> set of line numbers that are valid targets for inline review comments."""
    result: dict[str, set[int]] = {}
    for cl in parse_diff(diff_text):
        result.setdefault(cl.file, set()).add(cl.new_line)
    return result
