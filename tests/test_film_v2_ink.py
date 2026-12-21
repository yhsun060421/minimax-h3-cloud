import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import film_v2_ink as ink

@unittest.skipUnless((ROOT/'data/film-projects/white-gloves-v2/project.json').exists(), 'V1-V4 本地数据已删除')
class InkPlateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project, cls.path = ink.load_project('white-gloves-v2')
        cls.cues = {c['id']: c for c in ink.load_cues(cls.project, cls.path)}

    def test_every_cue_has_separate_emphasis_mask(self):
        self.assertEqual(set(self.cues), set(ink.ART))
        for cue_id, cue in self.cues.items():
            with self.subTest(cue=cue_id):
                plate, rect, look = ink.make_plate(cue, 3840, 2160)
                self.assertGreater(plate.getchannel('R').getbbox()[2], 0)
                self.assertGreater(plate.getchannel('G').getbbox()[2], 0)
                self.assertGreater(sum(plate.getchannel('R').get_flattened_data()), sum(plate.getchannel('G').get_flattened_data()))
                self.assertGreaterEqual(rect[0], 0)
                self.assertLessEqual(rect[0] + rect[2], 1)
                self.assertGreaterEqual(rect[1], 0)
                self.assertLessEqual(rect[1] + rect[3], 1)

    def test_large_title_and_selected_keywords(self):
        self.assertGreater(ink.ART['t13'][3], 0.19)
        self.assertEqual(ink.EMPHASIS['t01'], '痕迹')
        self.assertEqual(ink.EMPHASIS['t10'], '罪')
        self.assertEqual(ink.EMPHASIS['t13'], '手套')

    def test_source_cues_are_restored_valid_chinese(self):
        expected = ['\u6bcf\u4e2a\u4eba\uff0c\u90fd\u4f1a\u7559\u4e0b\u75d5\u8ff9\u3002', '\u4ed6\u6bd4\u4efb\u4f55\u4eba\uff0c\u90fd\u61c2\u5f97\u5bfb\u627e\u3002', '\u4f60\u76f8\u4fe1\u7684\u5584\u610f', '\u4e5f\u8bb8\u53ea\u662f\u4f2a\u88c5', '\u4ed6\u5728\u4fdd\u62a4\u8c01\uff1f', '\u65f6\u95f4\uff0c\u4e0d\u591a\u4e86\u3002', '\u4e0d\u662f\u5bfb\u627e', '\u662f\u62b9\u53bb', '\u6700\u5e72\u51c0\u7684\u624b', '\u6700\u65e0\u6cd5\u6d17\u51c0\u7684\u7f6a', '\u6797\u9ed8\uff0c\u4f60\u75af\u4e86\uff01', '\u697c\u4e0a\u5f88\u5b89\u9759', '\u767d\u624b\u5957', '\u4ec0\u4e48\u75d5\u8ff9\u90fd\u6ca1\u7559\u4e0b\uff1f']
        self.assertEqual([self.cues[f't{i:02}']['text'] for i in range(1, 15)], expected)
        self.assertFalse(any('\ufffd' in c['text'] or 'ÿ' in c['text'] for c in self.cues.values()))

    def test_alpha_safe_prores_format_is_preserved(self):
        shader = ink.SHADER.read_text(encoding='utf8')
        self.assertIn('float stage=t*1.08', shader)
        self.assertIn('texture(tex,vec2(local.x,1.-local.y))', shader)
        self.assertIn("'-vf','format=yuva444p10le'", Path(ink.__file__).read_text(encoding='utf8'))

if __name__ == '__main__':
    unittest.main()
