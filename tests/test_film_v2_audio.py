import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from scipy.io import wavfile

MODULE = Path(__file__).resolve().parents[1] / 'scripts' / 'film_v2_audio.py'
spec = importlib.util.spec_from_file_location('film_v2_audio', MODULE)
audio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audio)

class FilmV2AudioTests(unittest.TestCase):
    def test_score_exact_duration_and_deterministic_non_silence(self):
        sections = [{'name':'intro','start':0,'end':2,'intensity':.2}, {'name':'drop','start':2,'end':2.5,'intensity':.02}, {'name':'climax','start':2.5,'end':4,'intensity':1}]
        a = audio.synth_score(4, sections)
        b = audio.synth_score(4, sections)
        self.assertEqual(a.shape, (4*audio.SR, 2))
        self.assertTrue(np.array_equal(a,b))
        self.assertGreater(float(np.sqrt(np.mean(a*a))), .01)
        self.assertLess(float(np.sqrt(np.mean(a[int(2.1*audio.SR):int(2.4*audio.SR)]**2))), float(np.sqrt(np.mean(a[:int(1.8*audio.SR)]**2))))

    def test_bundled_ffmpeg_resolution_fallback(self):
        original = audio.shutil.which
        try:
            audio.shutil.which = lambda _: None
            self.assertTrue(audio._ffmpeg().endswith('ffmpeg.exe'))
            self.assertTrue(audio._ffprobe().endswith('ffprobe.exe'))
        finally:
            audio.shutil.which = original

    def test_prepare_creates_grid_independent_cues_and_stems(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td)/'project.json'
            project.write_text(json.dumps({'format':{'target_duration_seconds':4}, 'music':{'sections':[{'name':'intro','start':0,'end':4,'intensity':.3}]}, 'sfx_cues':[{'id':'title','type':'title_hit','start':2,'duration':.5,'level_db':-11}]}),encoding='utf8')
            audio.prepare(project)
            out=Path(td)/'audio'
            sr,bgm=wavfile.read(out/'bgm.wav')
            self.assertEqual(sr,48000); self.assertEqual(bgm.shape,(192000,2)); self.assertGreater(np.max(np.abs(bgm)),0)
            beat=json.loads((out/'beat_map.json').read_text(encoding='utf8'))
            self.assertEqual(beat['beats'],[0,.5,1,1.5,2,2.5,3,3.5])
            self.assertIn('confidence',beat['beat_confidence']['meaning'])
            self.assertEqual(beat['sfx'][0]['file'], 'audio/sfx/title.wav')
            self.assertTrue((project.parent/'audio/sfx/title.wav').exists())
            self.assertTrue((out/'ambient.wav').exists())
            self.assertTrue((out/'prepare_report.json').exists())
            self.assertTrue((out/'previews/intro.wav').exists())

    def test_mix_uses_core_native_stem_and_reports_measured_ducking(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td); (base/'output').mkdir()
            project=base/'project.json'
            project.write_text(json.dumps({'id':'smoke','format':{'target_duration_seconds':4,'loudness_lufs':-14,'true_peak_dbtp':-1.3},'music':{'seed':13,'sections':[{'name':'build','start':0,'end':4,'intensity':.7}]},'sfx_cues':[]}),encoding='utf8')
            t=np.arange(4*audio.SR)/audio.SR; voice=.1*np.sin(2*np.pi*220*t); pcm=(np.column_stack([voice,voice])*32767).astype(np.int16)
            wavfile.write(base/'output/diegetic_audio.wav',audio.SR,pcm)
            audio.prepare(project); audio.mix(project)
            report=json.loads((base/'audio/mix_report.json').read_text(encoding='utf8'))
            self.assertTrue((base/'audio/mix.wav').exists())
            self.assertTrue((base/'audio/stems/bgm_ducked.wav').exists())
            self.assertTrue(report['native_audio_preserved'])
            self.assertLessEqual(report['output_metrics']['sample_peak_dbfs'],-1.0)
            self.assertLess(report['ducking']['mean_attenuation_db'],-6)

if __name__ == '__main__': unittest.main()
