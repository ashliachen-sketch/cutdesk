import copy
import unittest
from pathlib import Path
from unittest.mock import patch
from project_audit import audit_project

class SceneReuseTests(unittest.TestCase):
    def test_delivery_rejects_reused_or_removed_scene(self):
        project={'groups':[{'title':'场景','shots':[{'file':'scene.mov','seconds':1}]}], 'constraints':{'uniqueSceneSources':['scene.mov'],'forbiddenSceneSources':['deleted.mov']}}
        meta={'streams':[{'codec_type':'video'}],'format':{'duration':'10'}}
        with patch('project_audit.probe',return_value=meta):
            self.assertTrue(audit_project(Path('/tmp'),project)['passed'])
            duplicate=copy.deepcopy(project)
            duplicate['groups'][0]['shots']*=2
            self.assertFalse(audit_project(Path('/tmp'),duplicate)['passed'])
            removed=copy.deepcopy(project)
            removed['groups'][0]['shots'][0]['file']='deleted.mov'
            self.assertFalse(audit_project(Path('/tmp'),removed)['passed'])

    def test_header_badges_share_anchor_and_stay_above_media(self):
        import tempfile
        from PIL import Image
        from render import caption_image
        with tempfile.TemporaryDirectory() as directory:
            boxes=[]
            for i,text in enumerate(['选择胶片','C41','模拟冲洗']):
                path=Path(directory)/f'{i}.png'
                caption_image(text,24,'headerRight',path)
                boxes.append(Image.open(path).getbbox())
            self.assertEqual(len({box[2] for box in boxes}),1)
            self.assertTrue(all(box[1]==64 and box[3]<150 for box in boxes))

    def test_required_selfie_cannot_silently_disappear(self):
        project={'groups':[{'title':'场景','shots':[{'file':'scene.mov','seconds':1}]}], 'constraints':{'requiredSelfies':['selfie.mov']}}
        with patch('project_audit.probe',return_value={'streams':[{'codec_type':'video'}],'format':{'duration':'10'}}):
            self.assertFalse(audit_project(Path('/tmp'),project)['passed'])
            project['groups'][0]['shots'].append({'file':'selfie.mov','seconds':1})
            self.assertTrue(audit_project(Path('/tmp'),project)['passed'])

    def test_locked_music_cannot_be_silently_replaced(self):
        project={'groups':[{'title':'场景','shots':[{'file':'scene.mov','seconds':1}]}], 'music':'original.mp3','musicLift':74.6,'constraints':{'lockedMusicFile':'original.mp3','lockedMusicLift':74.6}}
        with patch('pathlib.Path.is_file',return_value=True), patch('project_audit.probe',return_value={'streams':[{'codec_type':'video'},{'codec_type':'audio'}],'format':{'duration':'10'}}):
            self.assertTrue(audit_project(Path('/tmp'),project)['passed'])
            project['music']='new-loop.wav'
            self.assertFalse(audit_project(Path('/tmp'),project)['passed'])

    def test_old_voice_file_cannot_replace_required_breath_edit(self):
        project={'groups':[{'title':'场景','shots':[{'file':'scene.mov','seconds':1}]}], 'constraints':{'requiredVoiceFiles':['edited.wav']}}
        with patch('project_audit.probe',return_value={'streams':[{'codec_type':'video'}],'format':{'duration':'10'}}):
            self.assertFalse(audit_project(Path('/tmp'),project)['passed'])
