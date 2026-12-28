"""Re-extract each registered material inside the same Blender as the bake.

This is intentionally separate from the Python-only manifest test. Reading
sRGB/JPEG through a different decoder is not byte-exact across platforms.
"""
import json
from pathlib import Path
import sys

def replay(result, read_donor):
    if not result.get('donors'):
        raise ValueError('Empty material receipt')
    for key, record in sorted(result['donors'].items()):
        if key != record['source'] or read_donor(key).stats != record:
            raise ValueError('Exemplar parameters changed: '+key+
                '. Check library, decoder, OCIO and Blender build before rebaking.')
    return len(result['donors'])

if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from exemplar_relief import load_cc0
    result=Path(sys.argv[sys.argv.index('--')+1])
    count=replay(json.loads(result.read_text('utf-8-sig')),load_cc0)
    print('Replayed',count,'verified CC0 material profiles')
