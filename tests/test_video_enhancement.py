import unittest
from pathlib import Path
from unittest.mock import patch
from project_audit import audit_project
from video_enhancement import detail_filters

class EnhancementTests(unittest.TestCase):
    def test_optional_enhancement_has_safe_named_profiles(self):
        self.assertEqual(detail_filters(None), ('',''))
        self.assertIn('hqdn3d=', detail_filters('lowlight')[0])
        self.assertIn('cas=', detail_filters('lowlight')[1])
        with self.assertRaises(ValueError):detail_filters('unknown')

    def test_offbeat_cuts_are_rejected(self):
        project={'groups':[{'title':'节拍','shots':[{'file':'a.mov','seconds':1},{'file':'b.mov','seconds':1}]}], 'beatAlignment':{'beats':[0,1,2],'tolerance':1/30}}
        meta={'streams':[{'codec_type':'video'}],'format':{'duration':'10'}}
        with patch('project_audit.probe',return_value=meta):
            self.assertTrue(audit_project(Path('/tmp'),project)['passed'])
            project['groups'][0]['shots'][0]['seconds']=1.15
            self.assertFalse(audit_project(Path('/tmp'),project)['passed'])
