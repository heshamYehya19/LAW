"""Generate the Arabic voice-over per scene with Edge TTS and record durations.
   python video/tts.py   -> video/build/audio/<id>.wav + video/build/durations.json"""
import asyncio
import json
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'build' / 'audio'
OUT.mkdir(parents=True, exist_ok=True)
FF = imageio_ffmpeg.get_ffmpeg_exe()


async def main():
    cfg = json.loads((ROOT / 'narration.json').read_text(encoding='utf-8'))
    durations = {}
    for s in cfg['scenes']:
        mp3 = OUT / f"{s['id']}.mp3"
        wav = OUT / f"{s['id']}.wav"
        await edge_tts.Communicate(s['text'], cfg['voice'], rate=cfg['rate']).save(str(mp3))
        # trim leading/trailing silence, normalize to 48k stereo wav
        subprocess.run([FF, '-y', '-loglevel', 'error', '-i', str(mp3), '-af',
                        'silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse',
                        '-ar', '48000', '-ac', '2', str(wav)], check=True)
        with wave.open(str(wav)) as w:
            durations[s['id']] = round(w.getnframes() / w.getframerate(), 3)
        mp3.unlink()
        print(f"{s['id']}: {durations[s['id']]}s")
    (ROOT / 'build' / 'durations.json').write_text(json.dumps(durations, indent=1), encoding='utf-8')
    print('total narration', round(sum(durations.values()), 1), 's')


asyncio.run(main())
