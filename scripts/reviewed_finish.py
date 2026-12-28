"""Run the project-authored local finish script on the reviewed scene, tracking subsequent loads."""
import bpy, runpy, sys
from pathlib import Path

root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
target=root/'assembly/base.blend'
script=root/'assembly/finish.py'
opened=[]
@bpy.app.handlers.persistent
def observe(_):
    opened.append(bpy.data.filepath)

bpy.app.handlers.load_post.append(observe)
bpy.ops.wm.open_mainfile(filepath=str(target),use_scripts=False,load_ui=False)
sys.path.insert(0,str(script.parent))
sys.argv[sys.argv.index('--')-1]=str(script)
runpy.run_path(str(script),run_name='__main__')
if not opened or any(not path or Path(path).resolve()!=target for path in opened):
    raise RuntimeError('The bake replaced the approved scene: '+str(opened))
(root/'evidence/finish-loaded.txt').write_text(str(target),'utf8')
