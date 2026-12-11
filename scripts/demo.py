"""Generate a redistributable synthetic project. No private media, models or AI calls."""
import argparse,json,sys,wave,math,array
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from project_engine import start
p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=Path('private/demo'));p.add_argument('--render',action='store_true');args=p.parse_args()
data=args.data.resolve();root=data/'画布素材';root.mkdir(parents=True,exist_ok=True)
shots=[];assets=[]
for i,color in enumerate(['#9C543B','#367A80','#CDA671']):
    name=f'demo-{i}.png';im=Image.new('RGB',(540,720),color);d=ImageDraw.Draw(im);d.rectangle((50,80,490,500),outline='#EEE5D3',width=8);d.text((65,550),f'CUTDESK / SHOT {i+1}',fill='white');im.save(root/name)
    assets.append(dict(id=f'a{i}',file=name,type='image',name=name,tags=[],category='Synthetic'));shots.append(dict(file=name,start=0,seconds=1,mute=True))
project=dict(title='CutDesk synthetic demo',groups=[dict(nodeId='demo-cut',title='Three shots',shots=shots,tracks=[])],constraints=dict(maxDuration=3))
graph=dict(nodes=[dict(id='demo-bin',kind='bin',title='Synthetic media',x=25,y=25,assets=[a['id'] for a in assets],clips=[],cards=[]),dict(id='demo-cut',kind='cut',title='Demo',x=370,y=25,assets=[],clips=[dict(id=f'c{i}',a=a['id'],cards=[]) for i,a in enumerate(assets)],cards=[],grade='原色',selected=0,planning=dict(plans=[dict(title='Three shots',shots=shots)]))],assets=assets,edges=[],pan=[0,0],scale=1,voiceMigrated=True,engineMigrated=True)
(data/'当前画布备份.json').write_text(json.dumps(graph,ensure_ascii=False,indent=2))
(data/'demo-project.json').write_text(json.dumps(project,ensure_ascii=False,indent=2))
if args.render:print(json.dumps(start(data,project),ensure_ascii=False))
else:print('Demo created. Start server with CUTDESK_DATA_DIR set to '+str(data))
