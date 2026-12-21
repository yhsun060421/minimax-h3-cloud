#!/usr/bin/env python3
"""Author a fresh V3 first-person-POV White Gloves trailer from the source script and V3 references."""
import json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'data/film-projects/white-gloves-v3'
BASE.mkdir(parents=True, exist_ok=True)
N = 'no on-screen text, no captions, no subtitles, no logos, no watermarks, no overlay graphics.'
LOOK = ('Photorealistic restrained Chinese psychological crime thriller, anamorphic 35mm film, wet specular texture, '
        'deep cyan-black shadows and motivated crimson neon highlights, fine silver-halide grain, natural skin and anatomy. '
        'The red-blue light always comes from a broken old neon sign outside the home, never a police car. '
        'Recurring anchors: gold award cup with blank base, overturned wine glass, silver evidence case, clear unused evidence bags, white latex gloves. '
        'No graphic gore.')
NOFACE = ('STRICT FIRST-PERSON POV: the camera IS Lin Mo, looking through his own eyes. Lin Mo face, eyes, spectacles, nose, mouth and full head are '
          'NEVER visible in any frame, reflection, window, mirror or photograph; no third-person observer view of Lin Mo. Where his body enters frame, '
          'show only his white latex-gloved hands, forearms, charcoal coat sleeves, dark trousers or shoes coming from below or the side. '
          'No male face, no male eyes, no male reflection.')
REFROLE = ('Use supplied reference image(s) ONLY for photographic style, cyan-red lighting palette, set dressing, prop design, camera height and first-person '
           'hand placement; remove any visible logo, label, brand, subtitle or watermark from the reference; never copy or invent a male face.')

def scene_prompt(scene, extra=''):
    return (f'Single cinematic production still, 16:9, 4096x2304, first-person POV of Lin Mo. SCENE IS THE HIGHEST PRIORITY: {scene} '
            f'{NOFACE} Show ONLY the hands, props, people and location explicitly requested; any reference image is visual reference only, not a person to copy. '
            f'{LOOK} {REFROLE} {extra} {N}')

rows = [
 ('s01', '第一滴血与白手套', 12, [
   (0, 4, 'extreme macro close-up', 'A single dark red droplet gathers on the wet edge of a pale marble coffee table and falls beside an overturned wine glass; the unlabelled base of a gold award cup catches cold light, broken glass and red-blue neon reflect in wet dark wood; no people.', 'macro slow dolly forward', '100mm macro', 'focus follows the falling drop', 'match cut on droplet impact'),
   (4, 8, 'POV hand close-up, low angle', 'Camera drops to Lin Mo own white latex-gloved hands entering from the bottom of frame; one hand opens the latch of a silver evidence case on the floor; neat tweezers and clean unused clear evidence bags sit inside, no labels or text.', 'short downward tilt and slow push', '50mm', 'rack from gloved fingers to case latch', 'foreground glove wipe'),
   (8, 12, 'POV low-angle living room', 'Camera moves forward as the white-gloved hand lifts a generic unlabelled white spray bottle and sends a fine cool mist over a dark blood trail on the wet wooden floor; in the background a motionless covered figure lies under a white sheet on the sofa; a white cloth and clear evidence bag rest on the floor; no face or head enters frame.', 'low slow tracking forward', '40mm', 'mist then covered figure in soft focus', 'mist haze wipe'),
 ], 'Start frame: extreme macro of one dark red blood drop at the marble table edge below the gold award cup, overturned wine glass, red-blue neon on wet wood; exact first-person camera height, no people. End frame: low first-person POV of a white latex-gloved hand holding an unlabelled white spray bottle with fine mist over a wet blood trail; silver case edge, clear bag and white cloth on floor, a motionless white-sheet-covered figure on the sofa behind, red-blue neon; no face.',
 'Extreme first-person POV looking through Lin Mo eyes as he sprays a dark blood trail on a wet wooden floor with a blank white bottle, gloved hand and black coat sleeve entering from lower right; silver case, white cloth and clear unused evidence bag on floor; motionless white-sheet-covered figure on sofa background; cyan-red neon window glow; exact first-person camera height; no labels or text.'),
 ('s02', '取证，还是毁证', 10, [
   (0, 4, 'POV overhead close-up', 'White latex-gloved hands open a clean silver evidence case on the wet marble table; inside lie neat metal tweezers, a black touch pen, clean gloves and unused clear evidence bags with no labels or writing; no face.', 'slow overhead push', '40mm', 'rack from tool case to open empty bag', 'case lid wipe'),
   (4, 10, 'POV macro to hand close-up', 'Tweezers in a white-gloved hand lift one tiny dark fibre from the table edge and hold it above an open clear evidence bag; the hand hesitates and withdraws without putting the fibre inside; the unused bag stays visibly empty; no face.', 'subtle lateral slide right', '85mm macro', 'fibre sharp then empty bag sharp', 'coat sleeve occlusion'),
 ], 'Start frame: first-person POV looking straight down at white latex-gloved hands opening a silver evidence case containing tweezers, black pen, clean gloves and unopened clear evidence bags, wet marble and red-blue reflections, no face. End frame: POV close-up of white-gloved fingers holding metal tweezers with one dark fibre over an open empty clear evidence bag, silver case and wet table below, cyan-red glow, no face.',
 'First-person POV overhead view of white latex-gloved hands opening a silver forensics case with tweezers and unopened clear evidence bags on a wet marble table, broken glass nearby, cyan-blue shadow and thin crimson highlight; camera at Lin Mo eye height looking down; no face, no text on any object.'),
 ('s03', '好人的另一面', 10, [
   (0, 5, 'POV bright memory, stairwell medium', 'Different sunny day: camera is Lin Mo eyes looking down at his own bare left hand and charcoal coat sleeve carrying a woven basket of greens and tomatoes up a sandy concrete stairwell; an elderly Chinese neighbour hand pats his wrist; only her smiling face and hand are visible; no male face.', 'gentle ascending handheld track', '35mm', 'warm basket foreground to her smile', 'basket edge wipe'),
   (5, 10, 'POV detail close-up', 'Night in the dark living room: a white-gloved hand sets the cleaned unlabelled gold award cup back on the marble table; the black coat cuff slides back revealing three thin fresh red scratches on Lin Mo inner wrist; his other hand pulls the cuff down; no face.', 'oblique short push', '75mm', 'rack from scratched wrist to gold base', 'whip to crimson darkness'),
 ], 'Start frame: first-person POV in warm sunny community stairwell, Lin Mo own bare hand and dark sleeve carrying a woven grocery basket with green vegetables and tomatoes, an elderly smiling Chinese woman hand patting his wrist at frame edge; no male face. End frame: dark living-room POV close-up of a white latex-gloved hand setting an unlabelled gold award cup on a marble table, coat cuff pulled back showing three thin red scratches on bare wrist, red-blue neon wet reflections; no face.',
 'First-person POV in a dark living room at night, white latex-gloved hand placing a blank-base gold award cup on a wet marble coffee table, dark coat sleeve sliding back to show three thin red scratches on inner wrist, red-blue neon spill across wet floor, broken glass fragments; no male face, no readable text.'),
 ('s04', '被删除的声音', 10, [
   (0, 4, 'POV low handheld close-up', 'Dusk street corner: Lin Mo own bare hand marked with three thin scratches extends a piece of food toward a wary tabby cat; the cat sniffs his wrist, flattens its ears, hisses and swipes; his hand jerks back; no male face.', 'handheld short creep', '50mm', 'cat eyes then scratched wrist', 'match cut on hiss'),
   (4, 10, 'POV low living-room close-up', 'Night living room: a white-gloved hand reaches under the sofa and pulls out a phone; its dim screen shows only an abstract waveform with NO letters or numbers; the thumb deletes the waveform, then slips the phone into the dark coat inner pocket; silver case on floor; no face.', 'tight shoulder POV orbit', '65mm', 'phone glow on glove then dark pocket', 'phone blackout wipe'),
 ], 'Start frame: first-person POV at dusk street corner, Lin Mo own bare hand with three thin red scratches offering food to a wary tabby cat near a glowing convenience-store window, cat ears flattened, crimson-blue dusk reflections; no male face, no readable signs. End frame: dark living-room first-person POV, white-gloved hand pushing a black phone with a dim abstract non-verbal waveform into a charcoal coat inner pocket, silver case and sofa edge, red-blue neon; no face, no readable digits or text.',
 'First-person POV looking down at Lin Mo own white latex-gloved hand sliding a black smartphone with only a dim abstract waveform into his dark coat pocket in a dark living room; sofa edge, silver case, wet floor and cyan-red neon, no face, no readable UI, digits, letters or logos.'),
 ('s05', '奖杯落下之前', 8, [
   (0, 4, 'POV low close-up', 'The entire visible gripping hand is covered by a smooth opaque white latex glove including every finger and thumb; it slowly lifts an unlabelled gold award cup at shoulder height; black coat sleeve overlaps the glove cuff; no bare hand and no face.', 'slow crane up with arm', '40mm', 'hold gold edge in sharp silhouette', 'occlusion cut at implied swing'),
   (4, 8, 'POV flashback, face close-up', 'Flashback: the wife matching the supplied woman face stares up toward camera in disbelief, eyes wide open, lips barely parted, one tear; the shadow of a raised arm crosses the wall; cut to black BEFORE any contact; no gore, no male face.', 'urgent micro push-in', '85mm', 'focus holds her wet eyes', 'blink to black'),
 ], 'Start frame: extreme low-angle first-person POV close-up, an entirely white-latex-gloved hand (all fingers fully covered) gripping and lifting an unlabelled gold award cup, charcoal coat sleeve, dark living room and red-blue neon behind; no bare hand, no male face. End frame: flashback close-up of the wife matching the supplied female reference, long dark hair, eyes wide open in fear looking up toward camera, dark living room, crimson-blue rim light; no gore, no male face, no gloved hand on her face.',
 'Flashback close-up of the wife matching the supplied female reference face, long dark hair, black top, staring upward in terror with wet wide-open eyes and slightly parted lips, flush tears, dark apartment behind her, red-blue neon rim; no face of Lin Mo, no violence or injury; restrained photorealistic cinematic still.'),
 ('s06', '霓虹从来不是警车', 10, [
   (0, 5, 'POV downward bathroom close-up', 'Looking down at a cold bathroom sink: white latex-gloved hands rinse a white cloth under running water, then press it to the edge of his own dark collar; the fogged mirror above shows only ceiling light and glove shapes, never a male face; silver case out of focus.', 'mirror dolly-in', '65mm', 'water then glove then collar', 'light flicker cut'),
   (5, 10, 'POV window medium', 'Camera looks through rain-streaked apartment window: an old broken sign of abstract red and blue neon tubes outside is the only source of coloured light; no police vehicle, no readable signage, no male reflection or face; living room, broken glass on floor below.', 'controlled slow pull-back', '32mm', 'reflection focus on abstract neon tubes', 'dark window mullion wipe'),
 ], 'Start frame: first-person POV looking down at a cold bathroom sink, white latex-gloved hands rinsing a white cloth under running water, dark collar at lower edge, fogged mirror above showing only ceiling light and glove shapes, no male face or reflection. End frame: first-person POV from a dark apartment window, rain-streaked glass and abstract broken red-blue neon tubes outside, wet living room and broken glass below, no police car, no readable sign, no male reflection or face.',
 'First-person POV at a rain-streaked dark apartment window, abstract broken red and blue neon tubing glowing outside beyond the glass, wet glass droplets, dark living-room interior and broken glass at lower frame, no police vehicle, no readable signage, no face or reflection of a man.'),
 ('s07', '原来，他在抹去痕迹', 10, [
   (0, 4, 'POV macro bathroom', 'White-gloved hand holds tweezers with one tiny dark fibre over a toilet bowl; the other hand flicks a small metal lighter; the fibre curls to ash and drops into the water; no face, no labels.', 'macro lateral slide', '100mm', 'flame then tweezers then falling ash', 'flame flare transition'),
   (4, 10, 'POV top-down floor close-up', 'Dark living room: a white-gloved hand wipes a dark crimson stain with a wet white cloth along the wooden floor; a blank white cleaning bottle, a black waterproof pouch and an unused clear evidence bag sit beside the open silver case; no readable text, no face.', 'overhead creeping rotation', '45mm', 'empty evidence bag remains crisp', 'black pouch wipes lens'),
 ], 'Start frame: first-person POV macro over a white toilet bowl, a white-gloved hand using metal tweezers to hold a dark fibre in a small metal-lighter flame, tiny ash falling toward water, cold cyan tile and red exception light, no face, no text. End frame: first-person POV looking down at a dark wet living-room floor, a white latex-gloved hand wiping a dark crimson stain with a white cloth, blank white bottle, black waterproof pouch and unused clear evidence bag beside an open silver case, red-blue neon reflections, no face, no labels.',
 'First-person POV looking down at a wet dark wooden floor, white latex-gloved hand wiping a restrained dark crimson stain with a white cloth, blank unlabelled white cleaning bottle, black waterproof pouch and clear unused evidence bag on the wet floor, open silver case edge, red-blue neon spill, no male face, no readable text.'),
 ('s08', '最温柔的手，最深的恐惧', 10, [
   (0, 4, 'POV doorway memory, medium close', 'Memory in a dark apartment doorway: the wife matching the supplied woman face backs away in terror, long dark hair, black top, clutching a phone near her chest; she looks toward camera; no attack or injury is shown, no male face or body.', 'handheld backward retreat', '40mm', 'her frightened face holds focus', 'door-frame foreground wipe'),
   (4, 7, 'POV macro hand close-up', 'White-gloved hands peel off one old glove and pull a pristine new white latex glove tight onto the other hand; a plain silver wedding band briefly gleams on a bare finger before disappearing under fresh latex; silver case below, no face.', 'slow lateral reveal', '75mm', 'wedding band then taut latex', 'latex snap cut to darkness'),
   (7, 10, 'POV intimate close-up', 'The clean white-gloved fingers gently close the dead wife eyes; she matches the supplied female reference, long dark hair, still face, dark living room floor, red-blue neon; no male face, no blood gore.', 'almost imperceptible push-in', '85mm', 'hold her closed eyelids and glove', 'cut to black'),
 ], 'Start frame: first-person POV toward a dark apartment doorway, the wife matching supplied female reference (long dark hair, black top) backing away in terror clutching a phone to her chest, eyes wide, no injury, no male face. End frame: first-person POV close-up of clean white latex-gloved fingers gently closing the eyes of the same dead wife lying on a dark living-room floor, long dark hair, red-blue neon reflections, no male face, no gore, no text.',
 'Extreme close-up of a dead woman matching the supplied female reference face, long dark hair spread on a dark floor, eyes closed, a clean white latex-gloved hand gently resting on her brow and closing her eyes; dark living room, red-blue neon highlights in wet floor, no male face, no blood gore, no text.'),
 ('s09', '擦肩而过', 11, [
   (0, 4, 'POV hand close-up', 'White-gloved hands close the latch of the silver evidence case; the cleaned unlabelled gold award cup stands on the wet marble coffee table behind; no face, no text.', 'short overhead pull', '50mm', 'case latches then gold trophy', 'case-lid foreground wipe'),
   (4, 11, 'POV descending stairwell track', 'Camera moves down a dim worn concrete stairwell as Lin Mo white-gloved hand carries the silver case at his side; a plainclothes detective and uniformed police climb past toward camera; the detective turns back from above and calls to camera; Lin Mo face never shown; his gloved hand and case in lower frame.', 'descending handheld track with motivated tilt', '35mm', 'police silhouettes then detective behind', 'dark stair railing wipe'),
 ], 'Start frame: first-person POV looking down at white latex-gloved hands snapping shut the latch of a silver evidence case on wet marble, gold award cup behind, dark coat sleeve, red-blue neon, no face. End frame: first-person POV descending a dim worn concrete stairwell, own white-gloved hand carrying silver case at lower right, a plainclothes detective and uniformed police climbing towards camera above, red lamp light, no male face.',
 'First-person POV on a dim concrete apartment stairwell, Lin Mo own white latex-gloved hand carrying a silver evidence case in lower right foreground, a plainclothes detective in dark coat and two uniformed police officers climbing up toward the camera, worn walls, cool window light and a single warm wall lamp, no male face, no readable text.'),
 ('s10', '没有留下的那一点', 15, [
   (0, 5, 'POV stairwell medium', 'Camera pauses on a dark stairwell landing, looking down at Lin Mo own white-gloved hand gripping the silver case; blurred uniformed police feet pass upward; a dark rain-streaked window at the landing reflects only the back of a dark-haired head and right ear from behind, face turned completely away and not visible; no male face; no readable text.', 'almost imperceptible push-in', '35mm', 'glove then dark window', 'rack focus transition'),
   (5, 10, 'POV window reflection macro', 'Camera pushes toward a rain-streaked dark window on the stair landing; in the faint reflection, only the back hairline behind the right ear of a dark-haired man is visible, a single tiny sesame-sized dried dark blood fleck sits at the hairline behind the ear; the face stays completely out of frame or turned away; no eyes, nose or mouth; no male face.', 'macro drift toward window reflection', '100mm', 'blood fleck sharp then silhouette', 'foreground coat wipe'),
   (10, 15, 'POV descending to near black', 'Camera descends the dim stairwell; his white-gloved hand and silver case fade into darkness; the last four seconds are a clean near-black empty frame with generous negative space for post-production titles; no generated text; no face.', 'long controlled dolly downward', '40mm', 'silhouette softens into black', 'end in black, no generated text'),
 ], 'Start frame: first-person POV on a dim dark stairwell landing, own white-gloved hand gripping a silver case in lower frame, blurred police feet passing upward, rain-streaked dark window and red-blue barely-there reflections, no male face, no readable text. End frame: near-black empty dark stairwell frame with only a faint white latex glove and silver case glint near lower right and generous black negative space; no face, no generated text, no watermark.',
 'Near-black empty dark stairwell, barely visible receding silhouette of a man in a dark coat holding a silver case, only the back of his head turned completely away from camera (no face), a tiny pale white latex glove glint at lower right, fading red rimlight, at least eighty percent clean black negative space, no text.'),
]

bridges = []
styles = [
 ('foreground_wipe', 'a dark coat sleeve crosses the lens and fills the frame before the silver case emerges', 'one slow lateral tracking move', 'cloth_rasp'),
 ('light_flicker', 'red-blue light fails into one beat of darkness and daylight softly exposes the next space', 'short push into black then pull out', 'electrical_sub_drop'),
 ('whip_pan', 'a rapid rightward whip pan streaks the street light and lands without a cut on the next composition', 'single rightward whip pan', 'whip_whoosh'),
 ('ink_bloom', 'dark crimson nonfigurative ink rolls from frame edges into a brief full occlusion, revealing the next scene', 'slow push through the occlusion', 'wet_reverse'),
 ('black_fog', 'thick black haze crosses the lens and thins to reveal the next first-person composition', 'a restrained continuous forward drift', 'sub_rumble'),
 ('match_tunnel', 'the camera passes through the darkest reflection and emerges into the cold bathroom detail', 'continuous push through black negative space', 'reverse_breath'),
 ('foreground_wipe', 'a white latex glove fills the entire image and drops away to reveal the next scene', 'single short left-to-right slide', 'latex_whoosh'),
 ('glitch', 'one restrained analog light tear sweeps across frame like a failing fluorescent exposure and clears to the closing case', 'single handheld drift', 'tape_glitch'),
 ('dark_doorway', 'a dark door jamb fully masks the lens and reveals the final dark stairwell in the same direction', 'single lateral doorway slide', 'door_sub_hit'),
]

# 14 motion text cues (IDs preserved for the shared Ink V3 Hero renderer; V3 copy is fresh).
cue_specs = [
 ('t01', '白手套，不是怕脏。', 2, 3, '白手套', 'upper_right', .075),
 ('t02', '是怕留下自己。', 18, 3, '留下', 'center', .075),
 ('t03', '每一道痕迹，都会说话。', 32, 2.5, '痕迹', 'upper_left', .08),
 ('t04', '他比任何人，都懂得寻找。', 44, 2.5, '寻找', 'center', .09),
 ('t05', '你相信的善意', 54, 3, '善意', 'center', .10),
 ('t06', '也许只是伪装', 67, 2.5, '伪装', 'center', .09),
 ('t07', '他在保护谁？', 78, 2, '谁', 'center', .11),
 ('t08', '时间，不多了。', 83, 2, '不多', 'center', .13),
 ('t11', '林默，你疯了！', 87, 2, '疯了', 'lower_third', .065),
 ('t09', '最干净的手', 92, 2, '手', 'upper_left', .09),
 ('t10', '最无法洗净的罪', 98, 3, '罪', 'center', .11),
 ('t12', '楼上很安静', 114, 2.5, '安静', 'center', .085),
 ('t13', '白手套', 119, 5, '手套', 'center', .25),
 ('t14', '什么痕迹都没留下？', 122, 2, '痕迹', 'lower_third', .055),
]

segments = []
for sid, title, duration, shots, first, last in rows:
    st = []
    for i, (a, b, framing, action, move, lens, focus, trans) in enumerate(shots):
        st.append(dict(index=i+1, start=a, end=b, framing=framing, action=action,
                       camera=dict(move=move, lens=lens, axis='preserve left-right geography and 180-degree line', focus=focus),
                       transition_out=dict(type=trans, motivation='on action or motivated foreground occlusion')))
    desc = (f'At 0.00 seconds, the opening of [Shot 1] aligns with <Picture 1>. At {duration:.2f} seconds, the end of the final shot aligns with <Picture 2>. '
            f'{LOOK} {NOFACE} This is a {duration}-second first-person sequence, strictly timed with the following shots. ')
    for sh in st:
        desc += (f"[Shot {sh['index']}] At {int(sh['start']//60):02d}:{sh['start']%60:06.3f}, until {sh['end']:.3f}s, {sh['framing']}. "
                 f"{sh['action']} Camera {sh['camera']['move']}, lens {sh['camera']['lens']}, {sh['camera']['focus']}. "
                 f"Transition out: {sh['transition_out']['type']}. ")
    desc += ('One dominant action and one dominant camera move per shot. Keep spatial axis, props, POV hand placement and identity coherent. '
             'No male face ever. Compose negative space for later graphics. ' + N)
    if sid == 's08':
        sound = ('No score. Ragged breath, cloth strain, latex stretching. From a distorted phone speaker only once, wife S2 with a natural frightened adult Mandarin female voice, '
                 'her own on-screen phone voice, says: <d>[Chinese] 林默，你疯了！</d> Then a sharply timed latex snap. No other voices.')
    elif sid == 's09':
        sound = ('Case latch hit, bootsteps racing on concrete stairs, police radio static. Detective S3, a single natural adult male Mandarin voice from above, calls once: '
                 '<d>[Chinese] 楼上刚有人报警，您看到什么了吗？</d> Leave space after the question. No other voices.')
    elif sid == 's10':
        sound = ('Police footsteps recede, rain and quiet breath. One uninterrupted consistent S1 voice performance, low controlled adult male Mandarin, offscreen narrator, '
                 'all words unhurried and intelligible across the 15 seconds: <d>[Chinese] 我从不相信完美犯罪。血会说话，手套也会。她留下的痕迹，我都替你擦干净了。没有痕迹，就没有罪。包括，最后那一点。</d> '
                 'No other voices and absolutely no singing.')
    else:
        sound = 'Diegetic sound only: wet drips, rain on glass, distant neon electrical hum, soft footsteps, latex creak, controlled breathing. No dialogue.'
    prompt = ('integrated_multimodal_description: ' + desc + '\n\noverall_soundscape: ' + sound +
              '\n\nnon_diegetic_music: N/A - no background music, no score, no musical instruments, no sung voices. Only the specified diegetic sound, speech and silence.')
    refs = {}
    if sid == 's01':
        refs = dict(start=['v3_trophy'], end=['v3_spray'])
    elif sid == 's02':
        refs = dict(start=['v3_gloves2'], end=['v3_gloves1'])
    elif sid == 's03':
        refs = dict(start=[], end=['v3_trophy'])
    elif sid == 's04':
        refs = dict(start=['v3_cat'], end=['v3_gloves2'])
    elif sid == 's05':
        refs = dict(start=['v3_trophy'], end=['v3_wife'])
    elif sid == 's06':
        refs = dict(start=['v3_gloves1'], end=[])
    elif sid == 's07':
        refs = dict(start=['v3_gloves2'], end=['v3_spray'])
    elif sid == 's08':
        refs = dict(start=['v3_wife'], end=['v3_wife'])
    elif sid == 's09':
        refs = dict(start=['v3_gloves2'], end=['v3_stairs'])
    elif sid == 's10':
        refs = dict(start=['v3_leave'], end=[])
    segments.append(dict(id=sid, title=title, kind='shot', mode='multi_shot', duration=duration, shots=st,
                         start_prompt=scene_prompt(first.split(' End frame:')[0].strip()), end_prompt=scene_prompt(last),
                         prompt=prompt, prompt_file=f'prompts/{sid}.txt',
                         refs=refs, keyframes=dict(first=f'keyframes/{sid}_first.png', last=f'keyframes/{sid}_last.png'),
                         video=f'clips/{sid}/video.mp4', audio_policy=dict(keep_diegetic=True, non_diegetic_music='N/A')))

cursor = 0
units = []
sfx = []
for i, s in enumerate(segments):
    frames = int(s['duration'] * 24)
    units.append(dict(id=s['id'], kind='shot', start=cursor/24, end=(cursor+frames)/24, start_frame=cursor, end_frame=cursor+frames,
                      source=s['video'], duration=s['duration'], aligned_beat=int(cursor/12)))
    cursor += frames
    if i < len(segments) - 1:
        style, effect, move, sf = styles[i]
        bid = f'b{i+1:02d}'
        a = segments[i]['id']; b = segments[i+1]['id']
        bfirst = f'frames/boundaries/{a}_last.png'; blast = f'frames/boundaries/{b}_first.png'
        bprompt = (f'SINGLE CONTINUOUS SHOT transition, no cuts, no jump cuts, first-person POV continuity. Begin EXACTLY on supplied actual last frame of '
                   f'{a}: maintain its composition, POV hand placement, props and lighting. End EXACTLY on supplied actual first frame of {b}. '
                   f'Main camera movement: {move}. One principal effect only: {effect}. Honor supplied endpoint framing, anatomy, direction and lighting. '
                   f'Lin Mo face is never visible. No new narrative objects. No dialogue. {N} '
                   f'No non-diegetic music, no score, no instruments, no sung voices; only diegetic transition ambience and the single transition sound.')
        bridges.append(dict(id=bid, kind='bridge', **{'from': a, 'to': b}, duration=2, generated_duration=2.084, style=style,
                            first_frame=bfirst, last_frame=blast, video=f'bridges/{bid}/video.mp4', prompt_file=f'prompts/{bid}.txt',
                            trim_frames=dict(head=1, tail=1), trim=dict(head_frames=1, tail_frames=1),
                            sfx=f'audio/sfx/{bid}_{sf}.wav', prompt=bprompt))
        units.append(dict(id=bid, kind='bridge', start=cursor/24, end=(cursor+48)/24, start_frame=cursor, end_frame=cursor+48,
                          source=f'bridges/{bid}/video.mp4', duration=2, head_frames=1, tail_frames=1, aligned_beat=int(cursor/12)))
        sfx.append(dict(id='sfx_'+bid, event='bridge', ref=bid, start=cursor/24, duration=2, type=sf, level_db=-9, fade_in=.02, fade_out=.5,
                        source=f'audio/sfx/{bid}_{sf}.wav', license='original deterministic synthesis'))
        cursor += 48
assert cursor == 124 * 24, cursor

cues = []
for i, (tid, text, start, duration, emphasis, pos, size) in enumerate(cue_specs):
    start_f, end_f = round(start*24), round((start+duration)*24)
    cues.append(dict(id=tid, text=text, emphasis=emphasis, start=start, duration=duration, end=start+duration,
                     start_frame=start_f, end_frame=end_f, style='blood_smoke' if i not in (1,3,8) else 'ink_bloom',
                     position=pos, scale=size, color='#a80b16', font='C:/Windows/Fonts/msyhbd.ttc', seed=5100+i,
                     align='center', effect='procedural crimson smoke, anisotropic ink spread, wet edge, particle droplets, restrained optical grain'))
    sfx.append(dict(id='sfx_'+tid, event='text_hit', ref=tid, start=start, duration=min(2, duration),
                    type='deep_boom_reverse_cymbal' if tid not in ('t11','t12','t13','t14') else 'heartbeat',
                    level_db=-11 if tid not in ('t13','t14') else -5,
                    source=f'audio/sfx/{tid}_hit.wav', license='original deterministic synthesis'))

skills = []
base_skills = ROOT / 'vendor/AI-Film-Skills/文娱岛_AI影视Skills_学生分享包_20261209/skills'
for n in ['ai-film-router','h3-script-video-prompter','h3-prompt-writing','director-laozhi','deepwhite-director-shooting-v3-7','neoimage-prompt-engine']:
    f = base_skills / n / 'SKILL.md'
    if f.exists(): skills.append(dict(name=n, path=f.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(f.read_bytes()).hexdigest()))

project = dict(
    schema_version=2, version=2, id='white-gloves-v3', title='白手套 · 第三版（第一人称）', fps=24,
    target_duration=124, target_duration_seconds=124,
    source_script='恐怖片素材/《白手套》AI短剧宣传片修改版.pdf',
    refs=dict(
        v3_spray='v3素材/190cacbde2909a0e493c2a747a236f8a.png',
        v3_gloves1='v3素材/20e1fa4a492f12d6950f4e95d5c9117f.png',
        v3_gloves2='v3素材/4b5ec9d2629854d3a84a4333343486ea.png',
        v3_wife='v3素材/8c5e6d08c37e560d7eb9d927b78d0725.png',
        v3_cat='v3素材/a836640649e422f81f8eac22f766bc1f.png',
        v3_stairs='v3素材/b4bdfeb8a361f466daa308910654dce1.png',
        v3_trophy='v3素材/c17b720979c5638c820a7dad5ab88723.png',
        v3_leave='v3素材/f31dc0bf7c0d01dd184d6e5516ccf4d6.png',
    ),
    format=dict(width=3840, height=2160, fps=24, target_duration_seconds=124, loudness_lufs=-14, true_peak_dbtp=-1),
    image=dict(model='gpt-image-2.6-free', size='4096x2304'),
    video=dict(aspect_ratio='16:9', megapixels=0.98, high_duration_megapixels=0.8, source_native_resolution='approximately 1MP; delivery is 4K upsampled'),
    characters=dict(
        S1=dict(name='林默', speaker_id='S1', voice_ref='audio/voice/S1_ref.wav', voice_mode='single_native_h3_performance', source_segment='s10',
                voice_desc='低沉克制的成年男声；仅 s10 一次连续 H3 表演，其他片段禁止重新合成该角色对白'),
        S2=dict(name='妻子', speaker_id='S2', voice_ref='audio/voice/S2_ref.wav', voice_mode='single_native_h3_performance', source_segment='s08',
                voice_desc='年轻成年女性，电话扬声器的惊恐声音；仅 s08 一次对白'),
        S3=dict(name='便衣刑警', speaker_id='S3', voice_ref='audio/voice/S3_ref.wav', voice_mode='single_native_h3_performance', source_segment='s09',
                voice_desc='成年男声，楼道上方的克制问话；仅 s09 一次对白'),
    ),
    music=dict(mode='single_continuous_track', duration_seconds=124, bpm=120, master='audio/bgm.wav', beat_map='audio/beat_map.json',
               source='original deterministic procedural composition', seed=20261218,
               sections=[dict(name='intro', start=0, end=12, intensity=.22), dict(name='build', start=12, end=40, intensity=.48),
                         dict(name='escalation', start=40, end=76, intensity=.78), dict(name='climax', start=76, end=102, intensity=1),
                         dict(name='drop', start=102, end=110, intensity=.12), dict(name='resolve', start=110, end=124, intensity=.88)]),
    segments=segments, bridges=bridges, text_cues=cues, sfx_cues=sfx,
    timeline=dict(fps=24, units=units, beat_map='audio/beat_map.json', total_frames=cursor),
    render=dict(width=3840, height=2160, fps=24, overlay='text/overlay/overlay_ink_v3_hero.mov',
                final_output='output/white-gloves-4k-v3.mp4',
                overlay_engine='custom deterministic GPU fragment-shader Ink V3 Hero track (reuses scripts/film_v2_ink.py with per-cue emphasis)', seed=20261218),
    provenance=dict(source='original PDF and v3素材 reference images only', v1_media_reuse=False, v2_media_reuse=False,
                    skills=skills, adaptation='124s first-person POV trailer: 106s narrative in 10 shots plus 18s of nine H3 FL2VA bridges; no male face ever; S1 monologue only once in s10 for voice consistency',
                    voice_policy='Single generated native performance per speaking role; source segments: S1 s10, S2 s08, S3 s09. CLI audio reference conditioning unsupported and not claimed.',
                    original_script_sha256=hashlib.sha256((ROOT/'恐怖片素材/《白手套》AI短剧宣传片修改版.pdf').read_bytes()).hexdigest(),
                    v3_reference_sha256={k: hashlib.sha256((ROOT/v).read_bytes()).hexdigest() for k,v in {
                        'v3_spray':'v3素材/190cacbde2909a0e493c2a747a236f8a.png','v3_gloves1':'v3素材/20e1fa4a492f12d6950f4e95d5c9117f.png',
                        'v3_gloves2':'v3素材/4b5ec9d2629854d3a84a4333343486ea.png','v3_wife':'v3素材/8c5e6d08c37e560d7eb9d927b78d0725.png',
                        'v3_cat':'v3素材/a836640649e422f81f8eac22f766bc1f.png','v3_stairs':'v3素材/b4bdfeb8a361f466daa308910654dce1.png',
                        'v3_trophy':'v3素材/c17b720979c5638c820a7dad5ab88723.png','v3_leave':'v3素材/f31dc0bf7c0d01dd184d6e5516ccf4d6.png'}.items()}
                    )
)
for d in ['prompts','keyframes','clips','bridges','frames/boundaries','audio/voice','audio/stems','audio/sfx','text/overlay','output','manifests']:
    (BASE/d).mkdir(parents=True, exist_ok=True)
for s in segments:
    (BASE/s['prompt_file']).write_text(s['prompt'], encoding='utf-8')
for b in bridges:
    (BASE/b['prompt_file']).write_text(b['prompt'], encoding='utf-8')
for name, obj in [('project.json', project), ('timeline.json', project['timeline']), ('text/text_cues.json', cues), ('sfx_cues.json', sfx)]:
    (BASE/name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'Authored V3: {len(segments)} segments, {len(bridges)} bridges, {len(cues)} cues, {len(sfx)} SFX, {cursor} frames / {cursor/24:.1f}s')
