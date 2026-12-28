"""Select a single existing local model package. No polling for arrivals or writes."""
import stat
import time
from pathlib import Path


_MODELS = {".glb", ".fbx", ".obj", ".blend"}
_ART = {".png", ".jpg", ".jpeg"}
_MATERIALS = _ART | {
    ".mtl", ".webp", ".tif", ".tiff", ".tga", ".exr", ".hdr", ".bmp", ".dds",
    ".ktx", ".ktx2", ".psd", ".avif", ".jp2", ".j2k", ".tx", ".bin",
}
_PARTS = {".part", ".partial", ".tmp", ".temp", ".crdownload", ".download",
          ".filepart", ".opdownload", ".aria2"}


def _stat(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise SystemExit(f"请使用实际目录和文件，不能通过链接或重解析点导入：{path}")
    return info


def _files(root, depth=None):
    """Enumerate plain files without following symlinks or Windows junctions."""
    stack = [(root, 0)]
    while stack:
        folder, level = stack.pop()
        for path in folder.iterdir():
            info = _stat(path)
            if stat.S_ISDIR(info.st_mode):
                if path.name.startswith((".", "~")) or path.suffix.lower() in _PARTS:
                    continue
                if depth is None or level < depth:
                    stack.append((path, level + 1))
            elif stat.S_ISREG(info.st_mode):
                yield path, info


def _snapshot(root):
    if not stat.S_ISDIR(_stat(root).st_mode):
        raise SystemExit(f"请选择已导入模型的文件夹：{root}")
    candidates = [p for p, _ in _files(root, 1)
                  if p.suffix.lower() in _MODELS and not p.name.startswith((".", "~"))]
    if not candidates:
        raise SystemExit("当前目录和一级子目录中没有已就绪的 GLB、FBX、OBJ 或 BLEND 文件。")
    if len(candidates) != 1:
        names = "、".join(sorted(str(p.relative_to(root)) for p in candidates))
        raise SystemExit(f"找到多份模型，请直接指定其中一份：{names}")
    model = candidates[0]
    package = model.parent
    stem = model.stem.casefold()
    artwork = []
    stamps = {}
    # A GLB has embedded resources. Other formats may use nested texture folders.
    external = model.suffix.lower() != ".glb"
    for path, info in _files(package, None if external else 0):
        name = path.name.lstrip(".~")
        while Path(name).suffix.lower() in _PARTS:
            name = Path(name).stem
        ext = Path(name).suffix.lower()
        same = path.parent == package and Path(name).stem.casefold() == stem
        sidecar = external and ext in _MATERIALS
        if name != path.name:
            if same or sidecar or (path.parent == package and name.casefold() == stem):
                raise SystemExit(f"配套文件可能仍在写入，请收齐后再导入：{path.name}")
            continue
        if same and ext in _ART:
            artwork.append(path)
        elif path != model and not sidecar:
            continue
        if not info.st_size:
            raise SystemExit(f"文件为空，请复制完整后再导入：{path.name}")
        stamps[path] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    if model not in stamps:
        raise SystemExit("模型在检查期间发生变化，请复制完成后重试。")
    if len(artwork) > 1:
        raise SystemExit(f"模型 {model.name} 有多张同名原画，请明确指定一张 PNG、JPG 或 JPEG。")
    return model, artwork[0] if artwork else None, stamps


def receive(folder: Path) -> tuple[Path, Path | None]:
    """Return absolute model and optional same-stem artwork paths after three samples."""
    try:
        root = Path(folder).expanduser().absolute()
        if not root.exists():
            raise SystemExit(f"目录不存在，请先导入模型或直接指定模型文件：{root}")
        first = _snapshot(root)
        for _ in range(2):
            time.sleep(0.25)
            if _snapshot(root) != first:
                raise SystemExit("模型、原画或配套文件仍在变化，请复制完成后重试。")
        return first[0], first[1]
    except OSError as exc:
        raise SystemExit(f"无法读取导入目录，请检查文件是否已复制完成及访问权限：{exc}") from exc
