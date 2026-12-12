"""Generate the Undertow score and sound effects with ElevenLabs.
usage: ELEVEN_KEY=... python3 generate.py [music] [sfx]   (both by default)
Files land in music/ and sfx/; existing files are skipped, so delete one to regenerate it."""
import json, os, sys, urllib.request, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.environ['ELEVEN_KEY']
API = 'https://api.elevenlabs.io/v1'

# One section per beat of the film. Durations add up to the 110 s film.
SECTIONS = [
  ('Prompt', 4800, ['near silence', 'one soft high felt piano note', 'faint room tone'], ['drums', 'loud']),
  ('Reveal', 4800, ['airy pad swelling in', 'open fifths', 'distant wordless synth choir', 'sense of sea air'], ['drums']),
  ('The tower', 12400, ['slow pulsing low strings', 'gentle felt piano ostinato', 'quiet anticipation', 'gradual crescendo'], ['drums', 'loud']),
  ('A year goes by', 15000, ['ticking clock-like pulse', 'rising string ostinato', 'low taiko hits building', 'growing sense of scale'], ['cheerful']),
  ('Undertow', 17000, ['muffled and deep', 'slow cello and low brass swells', 'vast reverberant organ pad', 'mournful whale-like melody', 'awe'], ['fast drums', 'bright']),
  ('Horizon', 14000, ['broad emotional orchestral theme', 'pipe organ', 'surging strings', 'steady build'], ['cheerful']),
  ('Ascent', 9500, ['soaring climax', 'full orchestra and pipe organ', 'rising and rising', 'overwhelming scale'], ['resolution']),
  ('Just Google', 16500, ['sudden drop to near silence', 'one sustained high string note', 'very sparse soft piano', 'held breath', 'tension'], ['drums', 'loud', 'melody']),
  ('Stand further back', 8000, ['massive immediate swell', 'huge orchestra and pipe organ', 'cosmic', 'the biggest moment of the score'], ['quiet start']),
  ('Coda', 8000, ['resolves to calm', 'three gentle bell tones', 'warm', 'fades to complete silence'], ['drums', 'loud']),
]
PLAN = {
  'positive_global_styles': ['minimalist cinematic film score', 'orchestral', 'pipe organ', 'strings', 'felt piano', 'awe and wonder', 'vast scale', 'instrumental'],
  'negative_global_styles': ['vocals', 'lyrics', 'EDM', 'rock drums', 'electric guitar', 'cheesy', 'lo-fi'],
  'sections': [{'section_name': n, 'positive_local_styles': p, 'negative_local_styles': q, 'duration_ms': d, 'lines': []} for n, d, p, q in SECTIONS],
}
assert sum(s[1] for s in SECTIONS) == 110000

# name: (prompt, seconds)
SFX = {
  'send':      ('soft subtle UI message send swoosh, short and airy, clean', 0.8),
  'bloom':     ('low cinematic swell rising into a wide airy whoosh that opens up', 3.2),
  'calm_sea':  ('calm open ocean ambience, gentle waves lapping, soft wind, distant seagulls, wide stereo, no music', 22),
  'gulls':     ('a few seagulls calling overhead over the open sea, distant cries', 6),
  'crash':     ('huge ocean wave crashing against a tall concrete tower, heavy splash and spray', 4),
  'rumble':    ('deep rumbling tremor as giant stone pillars rise out of the sea, grinding, heavy sub bass', 8),
  'storm_sea': ('stormy ocean ambience, heavy rolling waves and strong gusting wind, rough sea, no music', 20),
  'surf_hits': ('series of big waves smashing against concrete pillars one after another, heavy surf impacts', 8),
  'rush':      ('fast wind rush whoosh, swooping low over the water at speed', 5),
  'plunge':    ('plunging underwater, big splash then muffled bubbles as you dive into the ocean', 3),
  'deep':      ('deep underwater ambience, muffled low rumble, soft drifting bubbles, no music', 14),
  'whale':     ('humpback whale song, long low moaning call, underwater, reverberant', 7),
  'surface':   ('bursting up out of the water, surfacing splash into open air and wind', 2.5),
  'night_sea': ('calm ocean at night, gentle slow waves, light wind, wide and quiet, no music', 15),
  'ascent':    ('rising high altitude wind, soaring upward whoosh building in intensity', 10),
  'boom':      ('massive deep cinematic boom with long sub bass tail, huge reveal', 5),
  'orbs':      ('three soft glowing chime tones one after another, warm shimmering, magical', 4),
}

def post(path, body, out):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), method='POST',
                                 headers={'xi-api-key': KEY, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            open(out, 'wb').write(r.read())
        return f'{os.path.basename(out)}: ok'
    except urllib.error.HTTPError as e:
        return f'{os.path.basename(out)}: HTTP {e.code} {e.read()[:400]!r}'

jobs = []
want = sys.argv[1:] or ['music', 'sfx']
with cf.ThreadPoolExecutor(6) as ex:
    if 'music' in want:
        for take in (1, 2):
            out = os.path.join(HERE, 'music', f'score{take}.mp3')
            if not os.path.exists(out):
                jobs.append(ex.submit(post, '/music?output_format=mp3_44100_192',
                                      {'composition_plan': PLAN, 'model_id': 'music_v1'}, out))
    if 'sfx' in want:
        for name, (text, secs) in SFX.items():
            out = os.path.join(HERE, 'sfx', name + '.mp3')
            if not os.path.exists(out):
                jobs.append(ex.submit(post, '/sound-generation?output_format=mp3_44100_192',
                                      {'text': text, 'duration_seconds': secs, 'prompt_influence': 0.55}, out))
    for j in cf.as_completed(jobs):
        print(j.result(), flush=True)

# The quiet stretch under "That was just Google." Both full-score takes stayed loud there,
# so this is made on its own and laid in by mix.py.
if 'bridge' in want:
    out = os.path.join(HERE, 'music', 'bridge.mp3')
    if not os.path.exists(out):
        print(post('/music?output_format=mp3_44100_192', {
            'prompt': 'Very quiet, sparse cinematic interlude. One soft sustained high string note, a few slow felt piano notes with long gaps, '
                      'deep dark space, held breath, gentle tension, no drums, no percussion, instrumental, stays quiet the whole time, '
                      'ends on a faint unresolved note.',
            'music_length_ms': 18000, 'model_id': 'music_v1', 'force_instrumental': True}, out))
