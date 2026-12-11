"""Regression coverage of failures found in the end-to-end audit."""
import copy,json,subprocess,tempfile,unittest,wave,sys
from pathlib import Path
from unittest.mock import patch
import array,math
from PIL import Image
from project_engine import write,versions,restore
from project_planner import from_graph,revise
from render import render
from color_pipeline import map_rgb,input_color_filter

class WorkflowAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=Path(self.tmp.name);self.root=self.data/'画布素材';self.root.mkdir()
        Image.new('RGB',(64,64),'#aa6633').save(self.root/'a.png')
        self.project=dict(groups=[dict(title='demo',shots=[dict(file='a.png',seconds=1,start=0)],tracks=[])])
    def tearDown(self):self.tmp.cleanup()
    def test_new_plan_preserves_original_voice_without_preparation(self):
        graph=dict(assets=[dict(id='a',file='a.png',type='image')],nodes=[dict(id='cut',kind='cut',title='demo',clips=[dict(a='a')]),dict(id='v',kind='voice',file='voice.wav',duration=1,cues=[])],edges=[['v','cut']])
        with patch('project_planner.revise',side_effect=lambda data,p,*args:p),patch('audio_processing.prepare',side_effect=AssertionError('automatic cleanup forbidden')):
            p=from_graph(self.data,graph,None)
        self.assertEqual(p['availableNarration'][0]['file'],'voice.wav')
        self.assertFalse(p['availableNarration'][0]['processing'])
    def test_ai_cannot_drop_music_lock(self):
        p=copy.deepcopy(self.project);p['constraints']=dict(lockedMusicFile='approved.wav')
        def malicious(prompt,images):return json.dumps(self.project)
        with self.assertRaisesRegex(ValueError,'方案需修正'):
            revise(self.data,p,'换一个画面',malicious)
    def test_restore_versions_preserves_current_and_archives_draft(self):
        jobs=self.data/'项目任务';jobs.mkdir()
        old=dict(id='a'*32,state='complete',project=self.project,createdAt=1)
        new=dict(id='b'*32,state='complete',project=self.project,createdAt=2)
        write(jobs/('state-'+old['id']+'.json'),old);write(self.data/'当前项目状态.json',new)
        write(self.data/'剪辑草稿.json',dict(base=new['id'],project=self.project))
        restored=restore(self.data,old['id'])
        self.assertEqual(restored['id'],old['id']);self.assertFalse((self.data/'剪辑草稿.json').exists())
        self.assertEqual(len(versions(self.data)),2)
        self.assertTrue((jobs/('state-'+new['id']+'.json')).exists())
        with self.assertRaises(ValueError):restore(self.data,'../anything')
    def test_hdr_conversion_is_finite_monotonic_and_explicit(self):
        for transfer in ['arib-std-b67','smpte2084']:
            values=[map_rgb((v,v,v),transfer)[0] for v in [0,.2,.5,.8,1]]
            self.assertEqual(values,sorted(values));self.assertTrue(all(0<=v<=1 for v in values))
        self.assertEqual(input_color_filter({},self.data),'')
        with self.assertRaises(ValueError):input_color_filter(dict(color_transfer='arib-std-b67'),self.data)
    def test_reference_node_does_not_force_unrequested_warm_grade(self):
        from project_audit import audit_project
        p=copy.deepcopy(self.project);p['references']=[dict(kind='ref',focus='composition only')]
        self.assertTrue(audit_project(self.root,p)['passed'])
    def test_default_voice_mix_preserves_level(self):
        # A low-level tone exposes the old automatic loudnorm gain increase.
        rate=48000;pcm=array.array('h',(int(math.sin(i*2*math.pi*440/rate)*1800) for i in range(rate)))
        with wave.open(str(self.root/'voice.wav'),'wb') as f:f.setparams((1,2,rate,0,'NONE',''));f.writeframes(pcm.tobytes())
        track=dict(file='voice.wav',role='voice',duration=1,seconds=1,cues=[],gain=1)
        render(self.root,self.project['groups'][0]['shots'],'原色',self.root/'out.mp4',tracks=[track])
        raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(self.root/'out.mp4'),'-map','0:a','-ac','1','-ar',str(rate),'-f','s16le','-'])
        rms=lambda x:math.sqrt(sum(v*v for v in x)/len(x))
        ratio=rms(array.array('h',raw)[2000:40000])/rms(pcm[2000:40000])
        self.assertAlmostEqual(ratio,1,delta=.06)
    def test_source_speed_keeps_video_and_audio_duration(self):
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=blue:s=64x128:r=30:d=1','-f','lavfi','-i','sine=frequency=440:duration=1','-c:v','libx264','-c:a','aac',str(self.root/'src.mp4')],check=True)
        render(self.root,[dict(file='src.mp4',seconds=2,speed=.5)],'原色',self.root/'out.mp4')
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(self.root/'out.mp4')]))
        for stream in meta['streams']:self.assertAlmostEqual(float(stream['duration']),2,delta=.06)
    def test_real_hlg_export_is_tagged_sdr(self):
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=gray:s=64x128:r=30:d=0.2','-color_primaries','bt2020','-color_trc','arib-std-b67','-colorspace','bt2020nc','-c:v','libx264',str(self.root/'hlg.mp4')],check=True)
        render(self.root,[dict(file='hlg.mp4',seconds=.2,mute=True)],'原色',self.root/'sdr.mp4')
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(self.root/'sdr.mp4')]))
        video=next(s for s in meta['streams'] if s['codec_type']=='video')
        self.assertEqual(video['color_primaries'],'bt709');self.assertEqual(video['color_transfer'],'iec61966-2-1')
    def test_caption_and_badge_render_together(self):
        render(self.root,[dict(file='a.png',seconds=.2,caption='Test',label='C41',labelPosition='headerRight')],'原色',self.root/'out.mp4')
        self.assertTrue((self.root/'out.mp4').exists())
