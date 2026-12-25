# Sounds

The music and the effects of the simulator, made from scratch in Python: no recordings and no sound libraries. The MP3 files are in `web/src/sound/`; the scripts that make them are here. Change a script, not an MP3.

```sh
pip install -e ".[sound]"              # it needs ffmpeg too
python sound/make_effects.py           # all the effects
python sound/make_music.py             # all the layers of the music
python sound/make_effects.py out drill # one of them, in another folder
```

| Script | Contents |
| --- | --- |
| `synth.py` | what the others share: oscillators, noise, filters, reverbs, loops, the MP3 files |
| `make_effects.py` | engines, landings, docking, yard, messages, interface. `EFFECTS` lists them, with their peak and whether they repeat |
| `make_music.py` | the six layers of the music |

## Rules every sound follows

- The notes belong to the scale of the music, D F G A C, so nothing clashes with it.
- A file that repeats has 0.1 s more before and after, because MP3 adds silence at both ends: play it from 0.1 s, for the length of a turn. `web/src/sounds.ts` holds the lengths.
- The layers of the music last 204.8 s, or a quarter of it, so they stay in step.

## Adding a sound

Add it to `EFFECTS`, run the script, then add its name to `web/src/sounds.ts` and say in `web/src/soundscape.ts` when it is heard. A test checks that every sound has its file.
