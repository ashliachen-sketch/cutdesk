# Dependencies and references

This audit did not copy third-party editor source code into CutDesk. Repository-owned code is MIT; this does not relicense dependencies, model weights, uploaded media, fonts, music or external services.

- Pillow: HPND-style license; https://github.com/python-pillow/Pillow/blob/main/LICENSE
- FFmpeg is invoked as a separate installed program. Its build-dependent LGPL/GPL terms apply to FFmpeg itself: https://ffmpeg.org/legal.html . No FFmpeg binary is bundled.
- Optional faster-whisper: MIT, https://github.com/SYSTRAN/faster-whisper . Whisper model and runtime licenses remain their own.
- Optional Demucs: MIT, https://github.com/facebookresearch/demucs . Check model distribution terms separately.
- Optional ACE-Step: https://github.com/ace-step/ACE-Step-1.5 . Check code, model and service terms before distribution.
- Optional RNNoise model and Real-ESRGAN runtime/weights are not bundled. Check their individual licenses, including downloaded model licenses, before redistributing.
- Codex CLI and any AI/music service require the user's own authorized access. MIT does not grant service access.

Potential future integrations, not dependencies in this release:
- React Flow / xyflow: MIT. Preserve notices when integrating. https://github.com/xyflow/xyflow
- OpenTimelineIO: Apache-2.0. Retain license/NOTICE requirements when integrating. https://github.com/AcademySoftwareFoundation/OpenTimelineIO
- OpenCut-app/OpenCut: MIT. https://github.com/OpenCut-app/OpenCut
- givemotion: MIT. https://github.com/givemotion/givemotion
- LosslessCut: GPL-2.0; ComfyUI: GPL-3.0. Study architecture or invoke separately subject to terms; do not casually paste their implementation into an MIT package.

Licenses should be rechecked at the exact pinned commit before importing any source. A public GitHub repository without an appropriate license is not permission to copy its code.
