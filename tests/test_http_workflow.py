"""Real local HTTP + FFmpeg smoke test; no private footage or AI account needed."""
import json,os,re,socket,subprocess,sys,tempfile,time,unittest,urllib.request,urllib.error
from pathlib import Path
from PIL import Image

class HTTPWorkflowTests(unittest.TestCase):
    def test_import_render_note_revise_restore_and_reload(self):
        with tempfile.TemporaryDirectory() as td:
            data=Path(td)
            with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
            process=subprocess.Popen([sys.executable,'server.py'],cwd=Path(__file__).resolve().parents[1],env={**os.environ,'CUTDESK_PORT':str(port),'CUTDESK_DATA_DIR':str(data)},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                url=f'http://127.0.0.1:{port}'
                for _ in range(80):
                    try:html=urllib.request.urlopen(url,timeout=1).read().decode();break
                    except OSError:time.sleep(.05)
                else:self.fail('server failed to start')
                key=re.search(r'name="key" content="([^"]+)"',html)[1]
                def call(op,**fields):
                    req=urllib.request.Request(url+'/api',data=json.dumps(dict(op=op,**fields)).encode(),headers={'X-Key':key,'Content-Type':'application/json'})
                    return json.load(urllib.request.urlopen(req,timeout=30))
                self.assertIsNone(call('projectState'))
                self.assertTrue(call('diagnostics')['ready'])
                im=data/'demo.png';Image.new('RGB',(100,120),'#CC7755').save(im)
                req=urllib.request.Request(url+'/upload',data=im.read_bytes(),headers={'X-Key':key,'X-Name':'demo.png'})
                item=json.load(urllib.request.urlopen(req));f=item['file']
                graph=dict(nodes=[dict(id='cut',kind='cut',title='Demo',clips=[])],assets=[dict(id='a',type='image',file=f,name='Demo')],edges=[],pan=[0,0],scale=1)
                call('canvasSave',graph=graph);self.assertEqual(call('projectGraph'),graph)
                project=dict(title='Synthetic demo',groups=[dict(nodeId='cut',title='Demo',shots=[dict(file=f,start=0,seconds=.3,mute=True),dict(file=f,start=0,seconds=.3,mute=True)],tracks=[])])
                def render(p):
                    state=call('projectStart',project=p)
                    for _ in range(160):
                        status=call('projectState')
                        if status['state']!='running':break
                        time.sleep(.05)
                    self.assertEqual(status['state'],'complete',status.get('message'))
                    return status
                first=render(project)
                media=call('engineMedia',file=first['file'])
                request=urllib.request.Request(url+media,headers={'Range':'bytes=0-63'})
                response=urllib.request.urlopen(request);self.assertEqual(response.status,206);self.assertEqual(len(response.read()),64)
                note=call('projectNote',base=first['id'],time=.1,text='delete demo shot',kind='delete')
                revised=call('projectApplyNotes',base=first['id'],project=project,graph=graph)
                self.assertIn(note['id'],revised['appliedAnnotationIds']);self.assertEqual(len(revised['groups'][0]['shots']),1)
                second=render(revised);self.assertNotEqual(second['id'],first['id'])
                self.assertEqual(len(call('projectVersions')),2)
                self.assertEqual(call('projectRestore',id=first['id'])['id'],first['id'])
                self.assertEqual(call('projectState')['id'],first['id'])
            finally:process.terminate();process.wait(timeout=10)
