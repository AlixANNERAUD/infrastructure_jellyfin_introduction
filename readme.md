# Jellyfin introduction

Introduction video for the anneraud.fr Jellyfin server. The Bloom plugin plays this video before each film that the server shares with other servers.

The chosen introduction is concept G, "La Clé de voûte" (`scripts/concept_g_keystone.py`): 8.5 s, 1920x1080, 30 fps, with sound. Each release contains the final MP4 file. The other concepts stay in the repository for reference.

## Contents

| Path | Contents |
| --- | --- |
| `brief/` | Creative brief and stills of the first three concepts |
| `scripts/lib.py` | Shared Blender helpers: colours, easing, materials, monogram import, text |
| `scripts/concept_*.py` | One Blender scene for each concept |
| `scripts/mix.py` | Soundtrack mixer: sound effects plus locally synthesised layers |
| `scripts/assemble.sh` | Encodes frames and soundtrack to an MP4 file |
| `scripts/loudness_filter.sh` | Measures a soundtrack and gives the gain that brings it to -24 LUFS |
| `fonts/` | Newsreader and JetBrains Mono (SIL Open Font License). The `-Static` files are fixed instances of the variable fonts |
| `sound_effects/` | Generated music and sound effect layers used by `mix.py`. The `g_` files belong to concept G |
| `scripts/add_soundtrack.sh` | Replaces the audio of a rendered video with the soundtrack of `mix.py` |

## Requirements

- Blender 4.3 or later, from the system package manager.
- [uv](https://docs.astral.sh/uv/) for the Python dependencies (NumPy and a static ffmpeg binary).
- [mise](https://mise.jdx.dev/) for the task shortcuts. It is optional: each task is one command in `mise.toml`.

## Build

Run `mise run setup` once. The example builds concept C. Replace the letter and the script for the other concepts.

```sh
mise run render scripts/concept_c_monogram.py   # frames to build/renders/C/
mise run mix C                                  # soundtrack to build/renders/C.wav
mise run assemble C 4 introduction_c.mp4        # 4 second MP4 in build/
```

`scripts/render.sh` holds a lock file, so only one Blender render runs at a time. A second render waits for the first.

Set `STILLS` to a comma-separated list of frame numbers (for example `STILLS=30,90`) to render only these frames as still images.

Set `FFMPEG` to use another ffmpeg binary.

`assemble` and `add_soundtrack.sh` set the audio to -24 LUFS integrated with one fixed gain. Films play at about -24 to -27 LUFS, so the introduction is not louder than the film after it. The true peak stays at -1.5 dBFS or lower. If the gain to -24 LUFS would put the true peak above this limit, the script lowers the gain, the output is quieter than -24 LUFS, and the script writes a warning.

When the frames were rendered on another machine, add the soundtrack to the rendered video instead of `assemble`:

```sh
mise run mix G
scripts/add_soundtrack.sh G_preview.mp4 G introduction_g.mp4
```

## Bloom limits

Bloom accepts MP4, M4V, MOV, WebM and MKV files up to 100 MB. Upload the video in Dashboard, Bloom, Libraries.
