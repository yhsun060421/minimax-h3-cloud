import json, unittest, tempfile, subprocess
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import film_v2_core as core

def project():
    segs=[]
    for i,d in enumerate([12,10,10,10,8,10,10,10,11,15]):
        sid=f's{i+1:02d}'; segs.append({'id':sid,'kind':'shot','duration':d,'prompt':'integrated_multimodal_description: camera move. no on-screen text, no subtitles, no logos, no watermarks.\noverall_soundscape: diegetic.\nnon_diegetic_music: N/A','shots':[{'start':0,'end':d,'framing':'wide','action':'walks','camera':{'move':'slow dolly-in','speed':'slow','direction':'forward','lens':'35mm'},'transition_out':{'type':'match cut'}}]})
    return {'version':2,'id':'white-gloves-v2','fps':24,'target_duration':124,'segments':segs,'bridges':[{'id':f'b{i+1:02d}','from':segs[i]['id'],'to':segs[i+1]['id'],'duration':2,'prompt':'wipe transition'} for i in range(9)]}
class CoreTests(unittest.TestCase):
    def test_valid_124_second_plan(self): self.assertEqual(core.validate_project(project(),Path('data/film-projects/white-gloves-v2')),[])
    def test_rejects_v1_source_paths(self):
        p=project(); p['segments'][0]['video']='../white-gloves/clips/s01.mp4'
        self.assertTrue(any('V1 media path forbidden' in x for x in core.validate_project(p,Path('data/film-projects/white-gloves-v2'))))
    def test_rejects_noncontiguous_shot_intervals(self):
        p=project(); p['segments'][0]['shots']=[{'start':0,'end':5,'framing':'wide','action':'walk','camera':{'move':'track'},'transition_out':'cut'},{'start':6,'end':12,'framing':'close','action':'look','camera':{'move':'push'},'transition_out':'fade'}]
        self.assertTrue(any('contiguous' in x for x in core.validate_project(p,Path('.'))))
    def test_rejects_shot_total_not_equal_to_segment(self):
        p=project(); p['segments'][0]['shots'][0]['end']=11
        self.assertTrue(any('intervals end' in x for x in core.validate_project(p,Path('.'))))
    def test_requires_exact_three_prompt_fields(self):
        p=project(); p['segments'][0]['prompt'] += '\noverall_soundscape: duplicate'
        self.assertTrue(any('exactly one overall_soundscape' in x for x in core.validate_project(p,Path('.'))))
    def test_project_refs_cannot_point_to_v1_media(self):
        p=project(); p['refs']={'bad':'data/film-projects/white-gloves/clips/s01.mp4'}
        self.assertTrue(any('project.refs.bad' in x for x in core.validate_project(p,Path('.'))))
    @unittest.skipUnless((Path(__file__).resolve().parents[1]/'data/film-projects/white-gloves-v2/project.json').exists(), 'V1-V4 本地数据已删除')
    def test_actual_project_validates(self):
        path,data=core.load_project('white-gloves-v2')
        self.assertEqual(core.validate_project(data,path.parent),[])
    @unittest.skipUnless((Path(__file__).resolve().parents[1]/'data/film-projects/white-gloves-v2/project.json').exists(), 'V1-V4 本地数据已删除')
    def test_cloud_actions_default_to_one_worker(self):
        from unittest.mock import patch
        with patch.object(core,'gen_stage',return_value=0) as stage:
            self.assertEqual(core.main(['--project','white-gloves-v2','shots']),0)
            self.assertEqual(stage.call_args.args[0].workers,1)
    @unittest.skipUnless((Path(__file__).resolve().parents[1]/'data/film-projects/white-gloves-v2/project.json').exists(), 'V1-V4 本地数据已删除')
    def test_cloud_actions_reject_parallel_workers(self):
        with self.assertRaises(SystemExit): core.main(['--project','white-gloves-v2','shots','--workers','2'])
    def test_exact_frame_budget(self):
        p=project(); p['target_duration']=125
        self.assertTrue(any('planned timeline' in x for x in core.validate_project(p,Path('.'))))
    def test_cache_invalidates_on_dependency_hash(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'x'; f.write_bytes(b'first'); out=Path(d)/'out'; out.write_bytes(b'generated')
            deps={'src':core.dep_manifest(f)}; entry={'dependencies':deps,'output':core.dep_manifest(out)}
            self.assertTrue(core.valid_cached(entry,deps,out)); f.write_bytes(b'changed')
            self.assertFalse(core.valid_cached(entry,{'src':core.dep_manifest(f)},out))
    def test_normalized_shot_keeps_full_range_exact_frames_and_audio(self):
        from PIL import Image, ImageStat
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); clip=root/'clips'/'s01'; clip.mkdir(parents=True)
            source=clip/'video.mkv'
            ff=core.FFMPEG
            subprocess.run([str(ff),'-y','-f','lavfi','-i',"color=c=black:s=160x90:r=24:d=2.041667,geq=lum='N*5':cb=128:cr=128",'-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=2.041667','-map','0:v:0','-map','1:a:0','-frames:v','49','-c:v','ffv1','-c:a','pcm_s16le',str(source)],check=True,capture_output=True)
            segment={'id':'s01','duration':2.0}
            normalized=core.normalize_shot(source,root,segment,24)
            self.assertEqual(core.probe_frames(normalized)[0],48)
            normalized_entry=core.read_manifest(root/'clips'/'normalized_manifest.json')['s01']
            self.assertEqual(normalized_entry['dependencies']['source']['sha256'],core.sha(source))
            audio=subprocess.run([str(core.FFPROBE),'-v','error','-select_streams','a:0','-show_entries','stream=codec_type','-of','csv=p=0',str(normalized)],capture_output=True,text=True,check=True)
            self.assertIn('audio',audio.stdout)
            first=root/'first.png'; last=root/'last.png'
            core.extract_boundary(normalized,first,'first'); core.extract_boundary(normalized,last,'last')
            self.assertEqual(core.read_manifest(last.with_suffix('.json'))['source_sha256'],core.sha(normalized))
            first_level=ImageStat.Stat(Image.open(first).convert('L')).mean[0]
            last_level=ImageStat.Stat(Image.open(last).convert('L')).mean[0]
            self.assertLess(first_level,25); self.assertGreater(last_level,200)
    def test_invoke_h3_ignores_old_mp4_outside_fresh_attempt(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); stale=root/'old.mp4'; stale.write_bytes(b'old'*40000)
            def fake_popen(command,**kwargs):
                attempt=Path(command[command.index('--output-dir')+1])
                fresh=attempt/'current.mp4'; fresh.write_bytes(b'new'*40000)
                return SimpleNamespace(wait=lambda timeout:0)
            with patch.object(core,'h3_env',return_value={}), patch.object(core,'probe_frames',return_value=(48,'24/1')), patch.object(core.subprocess,'Popen',side_effect=fake_popen):
                result=core.invoke_h3('prompt',root,2,0.98,None,None,root/'job.log')
            self.assertTrue(result.is_file()); self.assertNotEqual(result.resolve(),stale.resolve())
            self.assertIn('_attempt_',str(result.parent))
    def test_prompt_for_bridge_no_music_and_text(self):
        text=core.prompt_for({'prompt':'slow pullback reveal'},2.084,True)
        self.assertIn('non_diegetic_music: N/A',text); self.assertIn('no on-screen text',text)
if __name__=='__main__': unittest.main()
