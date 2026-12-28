"""Bake bundled recipes on demand. Never consult pre-rendered image directories."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from PIL import Image


HERE = Path(__file__).resolve().parent
SIZE = 512
CHANNELS = ('color', 'orm', 'normal')


def _check_id(ident):
    if not isinstance(ident, str) or not re.fullmatch(r'[a-zA-Z0-9_-]+', ident) or ident == 'all':
        raise ValueError('Expected one procedural recipe id')


def _pixels(path):
    with Image.open(path, formats=['PNG']) as image:
        if image.mode != 'RGB' or image.size != (SIZE, SIZE):
            raise ValueError('Invalid generated RGB8 tile: ' + path.name)
        return image.tobytes()


@lru_cache(maxsize=6)
def _bake(ident, node):
    # Immutable RGB bytes only. Files are discarded when the subprocess returns.
    with tempfile.TemporaryDirectory(prefix='astra-tile-') as tmp:
        dest = Path(tmp) / 'new'
        subprocess.run([node, str(HERE/'library.cjs'), 'bake', ident, str(dest), str(SIZE)],
                       check=True, stdout=subprocess.DEVNULL)
        return tuple(_pixels(dest/f'{ident}-{key}.png') for key in CHANNELS)


def material(ident, node='node'):
    _check_id(ident)
    return {name:Image.frombytes('RGB', (SIZE,SIZE), data)
            for name,data in zip(CHANNELS, _bake(ident,node))}


def samples(items, node='node', normals=False):
    """Offline QA of every recipe, using only private per-invocation outputs."""
    ids = [item['id'] for item in items]
    for ident in ids:
        _check_id(ident)
    if not ids or len(set(ids)) != len(ids):
        raise ValueError('Expected a list of unique surface recipes')
    workers = min(6, os.cpu_count() or 1, len(ids))
    with tempfile.TemporaryDirectory(prefix='astra-swatch-') as tmp:
        root = Path(tmp)
        def bake_chunk(i):
            jobs = [dict(id=k, width=SIZE, channels='normal' if normals else None)
                    for k in ids[i::workers]]
            queue = root/f'jobs-{i}.json'
            queue.write_text(json.dumps(jobs), encoding='utf8')
            subprocess.run([node, str(HERE/'surface_masks.cjs'), str(queue), str(root/str(i))],
                           check=True, stdout=subprocess.DEVNULL)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(bake_chunk, range(workers)))
        for i, ident in enumerate(ids):
            folder = root/str(i % workers)
            def load(name):
                return Image.frombytes('RGB', (SIZE,SIZE), _pixels(folder/name))
            yield ident, load(ident+'.png'), load(ident+'-normal.png') if normals else None
