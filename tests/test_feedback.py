import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from project_engine import write
from feedback import execution_signature,revise_feedback
from material_advice import suggest

class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=Path(self.tmp.name);(self.data/'画布素材').mkdir()
        Image.new('RGB',(64,64),'red').save(self.data/'画布素材/a.png')
        self.project=dict(title='Demo',groups=[dict(title='Demo',shots=[dict(file='a.png',start=0,seconds=1)],tracks=[])])
        write(self.data/'当前项目状态.json',dict(id='a'*32,state='complete',project=self.project))
    def tearDown(self):self.tmp.cleanup()
    def test_metadata_only_edit_does_not_render_same_video(self):
        after=copy.deepcopy(self.project);after['title']='done';after['groups'][0]['shots'][0]['purpose']='updated'
        with patch('feedback.revise',return_value=after),self.assertRaisesRegex(ValueError,'没有改变实际'):
            revise_feedback(self.data,'a'*32,self.project,None,'shorten first',None)
        self.assertFalse((self.data/'剪辑草稿.json').exists())
    def test_added_defaults_are_not_a_real_edit(self):
        after=copy.deepcopy(self.project);after['groups'][0]['shots'][0].update(start=0.0,speed=1.0,mute=False,grade='原色',position='lowerQuarter')
        self.assertEqual(execution_signature(self.project),execution_signature(after))
    def test_real_edit_saves_draft_and_user_request(self):
        after=copy.deepcopy(self.project);after['groups'][0]['shots'][0]['seconds']=.5
        with patch('feedback.revise',return_value=after):result=revise_feedback(self.data,'a'*32,self.project,None,'shorten first',None)
        self.assertEqual(result['editHistory'][-1]['comment'],'shorten first')
        self.assertEqual(result['editHistory'][-1]['baseVersion'],'a'*32)
        self.assertEqual(json.loads((self.data/'剪辑草稿.json').read_text())['project'],result)
    def test_stale_or_running_version_never_calls_model(self):
        with patch('feedback.revise',side_effect=AssertionError('must not call')):
            with self.assertRaisesRegex(ValueError,'已有新版本'):revise_feedback(self.data,'b'*32,self.project,None,'edit',None)
            write(self.data/'当前项目状态.json',dict(id='a'*32,state='running',project=self.project))
            with self.assertRaisesRegex(ValueError,'渲染完成'):revise_feedback(self.data,'a'*32,self.project,None,'edit',None)
    def test_failure_keeps_old_render_state(self):
        before=(self.data/'当前项目状态.json').read_bytes()
        with patch('feedback.revise',side_effect=ValueError('model failed')),self.assertRaises(ValueError):revise_feedback(self.data,'a'*32,self.project,None,'edit',None)
        self.assertEqual((self.data/'当前项目状态.json').read_bytes(),before)
    def test_advice_uses_categories_and_real_files(self):
        seen=[]
        def ai(prompt,images):
            seen.append(prompt);return json.dumps(dict(summary='red',directions=[dict(title='demo',files=['a.png'],reference='quiet photo essay',searchTerms=['photo essay'])]))
        result=suggest(self.data,[dict(file='a.png',type='image',category='Architecture',tags=['roof'])],'slow observation',ai)
        self.assertIn('Architecture',seen[0]);self.assertIn('slow observation',seen[0]);self.assertEqual(result['directions'][0]['files'],['a.png'])
    def test_advice_rejects_invented_assets(self):
        def ai(*args):return json.dumps(dict(summary='x',directions=[dict(title='x',files=['unknown.mov'])]))
        with self.assertRaisesRegex(ValueError,'未导入'):suggest(self.data,[dict(file='a.png',type='image')],'',ai)
