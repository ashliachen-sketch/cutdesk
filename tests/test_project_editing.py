import copy,sys,tempfile,unittest,wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from project_editing import locate,trim_tracks,apply_notes,save_draft,mapped_note_time
from project_audit import audit_project
from project_engine import write

class EditRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.data=Path(self.temp.name);self.root=self.data/'画布素材';self.root.mkdir()
        Image.new('RGB',(16,16),'red').save(self.root/'a.jpg')
        with wave.open(str(self.root/'voice.wav'),'wb') as w:
            w.setparams((1,2,8000,0,'NONE','not compressed'));w.writeframes(b'\x00\x00'*8000*6)
        self.track=dict(file='voice.wav',role='voice',start=0,seconds=6,duration=6,offset=0,cues=[dict(start=0,end=2,text='前'),dict(start=2,end=4,text='中'),dict(start=4,end=6,text='后')])
        self.project=dict(groups=[dict(title='组',shots=[dict(file='a.jpg',start=0,seconds=2) for _ in range(3)],tracks=[self.track])],musicLift=6)
    def tearDown(self):self.temp.cleanup()
    def test_exact_cut_boundary_selects_next_shot(self):
        self.assertEqual(locate(self.project,2)['shot'],1)
        with self.assertRaises(ValueError):locate(self.project,6)
    def test_delete_ripples_audio_and_captions(self):
        result=apply_notes(self.data,self.project,[dict(id='n',time=2.5,kind='delete')],None)
        group=result['groups'][0];self.assertEqual(len(group['shots']),2)
        self.assertEqual([(t['start'],t['offset'],t['duration']) for t in group['tracks']],[(0,0,2),(4,2,2)])
        self.assertEqual([c['text'] for t in group['tracks'] for c in t['cues']],['前','后'])
        self.assertEqual(result['musicLift'],4)
        self.assertEqual(self.project['groups'][0]['tracks'][0]['duration'],6)
    def test_cannot_save_draft_against_old_version(self):
        write(self.data/'当前项目状态.json',dict(id='new'))
        with self.assertRaises(ValueError):save_draft(self.data,'old',self.project)
        self.assertTrue(save_draft(self.data,'new',self.project))
    def test_historical_note_follows_source_range(self):
        project=copy.deepcopy(self.project)
        project['groups'][0]['shots']=[dict(file='a.jpg',start=10,seconds=2,speed=2)]
        note=dict(time=6,target=dict(file='a.jpg',sourceStart=10,start=5,sourceSpeed=2))
        self.assertEqual(mapped_note_time(project,note),1)
        note['target']['file']='removed.jpg'
        self.assertIsNone(mapped_note_time(project,note))
    def test_old_freeform_feedback_keeps_source_context(self):
        note=dict(id='historic',kind='comment',time=500,target=dict(file='old.mov'),text='换掉画面')
        captured=[]
        def revise(project,text):captured.append(text);return project
        result=apply_notes(self.data,self.project,[note],revise)
        self.assertIn('old.mov',captured[0]);self.assertIn('historic',result['appliedAnnotationIds'])
    def test_audit_catches_truncated_voice(self):
        p=copy.deepcopy(self.project);p['groups'][0]['shots'].pop()
        result=audit_project(self.root,p)
        self.assertFalse(result['passed']);self.assertTrue(any(c['name']=='画面覆盖口播' and not c['passed'] for c in result['checks']))

if __name__=='__main__':unittest.main()
