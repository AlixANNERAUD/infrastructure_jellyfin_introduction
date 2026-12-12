# A cinematic Jellyfin intro · La Voûte de l’aube

**A key falls. A stone arch catches the light. The film begins.**

An 8.5-second **Jellyfin pre-roll video** made for the Anneraud home cinema. The camera travels through a vaulted hall and out over dark water, where the keystone completes the arch on a single musical hit. The Blender scene, Embree renderer and original sound design are included.

[**Download the intro and editable source bundle**](https://github.com/AlixANNERAUD/infrastructure_jellyfin_introduction/releases) · [**Guide de rendu en français**](docs/aube.md)

[![La Voûte de l’aube: a stone arch above blue water, lit by a warm seam as the keystone lands](docs/aube-preview.jpg)](https://github.com/AlixANNERAUD/infrastructure_jellyfin_introduction/releases)

## Use it in Jellyfin

1. Download `Anneraud-La-voute-de-l-aube.mp4` from **Releases**. The smaller `-compact.mp4` is an alternative.
2. In Bloom, open **Dashboard → Bloom → Libraries**, select the library and upload the MP4 as its intro.
3. Play a film to check framing and audio against your normal playback volume.

The file is **1080p at 30 fps**, with H.264 video and stereo AAC. The main version is **31 MB** and the compact version **12 MB**. The master’s integrated audio measures **−24 LUFS**.

## Make it your own

| Want to change… | Start here |
| --- | --- |
| The geometry, camera or keystone | Open the Blender scene in the editable release bundle, or regenerate it with [the scene script](scripts/concept_h_aube.py). |
| The stone, water, lighting or title effects | Edit [the C++ renderer](scripts/aube.cpp) and [optics](scripts/optics.hpp). |
| The timing, levels or stereo field | Edit [the soundtrack generator](scripts/partition.py), or mix the six WAV stems from the bundle. |
| The full render and export settings | Follow [the build guide](docs/aube.md) for Blender, Embree 4 and FFmpeg. |

The full source bundle includes the editable `.blend`, render scripts, exported geometry, six WAV stems and the calibrated mix. No online service is needed to render it once the dependencies are installed. **Blender's F12 does not produce the final look**: the scene feeds the custom renderer.

Earlier concepts, including *La Clé de voûte* (G), remain in [`scripts/`](scripts/) and the [release history](https://github.com/AlixANNERAUD/infrastructure_jellyfin_introduction/releases). The [font notices](fonts/OFL.txt) cover Newsreader and JetBrains Mono.
