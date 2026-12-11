import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from render import render

@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class RenderDurationTests(unittest.TestCase):
    def test_muted_short_source_audio_does_not_truncate_slow_video(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=blue:s=64x128:r=30:d=2','-f','lavfi','-i','sine=frequency=440:duration=0.3','-c:v','libx264','-c:a','aac',str(root/'input.mp4')],check=True)
            render(root,[{'file':'input.mp4','seconds':1.5,'speed':0.8,'mute':True}],'原色',root/'output.mp4')
            meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(root/'output.mp4')]))
            stream=next(s for s in meta['streams'] if s['codec_type']=='video')
            self.assertEqual(int(stream['nb_frames']),45)
            self.assertAlmostEqual(float(stream['duration']),1.5,places=3)
            self.assertAlmostEqual(float(stream['start_time']),0,places=3)
