from pathlib import Path


def safe_segment(part: str) -> bool:
    return part not in {"", ".", ".."} and not any(char in part for char in ("/", "\\", "\x00"))


def confined_path(root: Path, *parts: str, strict: bool = False) -> Path | None:
    if not all(map(safe_segment, parts)):
        return None
    path = root.joinpath(*parts)
    try:
        if (
            path.is_relative_to(root)
            and not path.is_symlink()
            and path.resolve(strict=strict) == path
        ):
            return path
    except (FileNotFoundError, NotADirectoryError, RuntimeError, ValueError):
        pass
    except OSError:
        if strict:
            raise
    return None
