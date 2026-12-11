# Workflow audit — 2026-12-07

## Release assessment

Worth publishing as an experimental, workflow-first AI-assisted editing workbench for creators who have ideas but do not want to organize media into folders. Not ready to market as an autonomous editor or a drop-in CapCut alternative. The distinctive part is human feedback → editable project → constrained execution → output audit → version restoration.

## Repairs in this audit

1. First project render dereferenced a null current state.
2. New browser local state prevented restoration of an existing server-side canvas.
3. Malformed localStorage JSON could stop the whole UI; quota errors could block server-side saves.
4. Replanning failure could fall through to rendering an old active project.
5. Planning silently denoised/shortened/sped up every available voice by 1.04×. It now preserves the selected voice file unless the user explicitly prepares it.
6. Voice tracks were automatically loudness-normalized and the full mix limited. These implicit voice changes are removed; normalization requires `normalize: true`.
7. FFmpeg's default mono→stereo conversion attenuated the voice. Explicit channel duplication preserves per-channel level.
8. Source video speed changed without matching audio speed. Audio now uses a tempo chain and padding to cover short source audio.
9. A static caption plus a badge overwrote the caption filter graph. Both now share one overlay graph.
10. HDR input was treated as SDR and final concat could lose color metadata. HLG/PQ transfer conversion and explicit final H.264/container color tags were added.
11. Any reference node forced a warm grade, blocking unrelated edits. Only an explicit required grade is now audited.
12. AI could remove locks from its result constraints. Existing music/voice locks are restored before auditing the proposed edit.
13. Main music looped unconditionally. Looping now requires explicit permission and short music is detected before project rendering.
14. Only font path was macOS-specific; it now supports a configured font and Linux fallbacks.
15. Historical files existed but the UI could not restore them. Added version listing and restoration, with current version and draft archived first.
16. Remote rendering uploaded only render.py, omitting imported modules. Dependency upload is fixed; remote execution remains unverified.
17. Added configurable port/data root, dependency diagnostics, ignored private media, MIT license, dependency notices and CI configuration.
18. Disabled voice nodes no longer participate in local preview matching.
19. Sentence selection no longer encodes each cue as MP3 before the final mix; final rendering trims the original voice source directly. This removes a source of encoder-delay seams.

20. Browser storage is namespaced by the configured data directory, preventing another project on the same port from inheriting unrelated local canvas state.

## Evidence and limits

- Automated tests use a disposable data directory and real FFmpeg. External AI calls are mocked only where testing rejection rules.
- A real browser test imported a synthetic photo, successfully called the actual Codex classifier, rendered a 1.2-second project, saved a timestamp deletion, rendered a 0.6-second revision, restored the earlier version and reloaded without losing feedback.
- HLG regression checks actual rendered output color tags. It does not establish perceptual matching on every real camera or player.
- Local ASR recognized a generated Chinese sentence, and music analysis detected 120.19 BPM / 16 beats from an eight-second 120 BPM pulse fixture. ASR splits still need review (one Chinese word crossed a cue boundary). Demucs, ACE-Step and SSH execution were not exercised.
- GitHub Actions has been configured locally; a remote CI run has not happened.
- The production case's approved output differs from the last canvas-native project. Several finishing scripts are outside this repository. Re-rendering the canvas alone is not a reproducible rebuild of the approved delivery.

## Priority roadmap

| Priority | Work | Definition of done |
|---|---|---|
| P0 | One canonical project and delivery manifest | Every published output records source hashes, timeline revision, music ranges, render settings and resulting hash; UI identifies external-script deliveries |
| P0 | Explicit edit scope and before/after diff | A two-word audio repair cannot modify other voice regions, music, color or shot order; regression compares unaffected samples/streams |
| P0 | Cancel/recover jobs | Durable job events, heartbeat, cancel route, child-process cleanup, last successful version retained |
| P1 | Rational frame/sample timeline | No cumulative fractional-frame drift; music offsets stored in samples, cut points on frames |
| P1 | Asset relinking / portable bundles | A fresh machine opens a licensed demo without original absolute paths |
| P1 | Continuous music and beat review | Explicit monotonic source range map; no hidden repeated chorus; downbeats separate from estimated beats |
| P1 | Preview/export color parity | Both consume the same graded proxies and color parameters, with HDR camera test fixtures |
| P1 | Multi-track UI and undo | Direct voice/music edit controls, waveform, history diff, safe undo |
| P2 | Motion/intro renderer integration | Intro and compositing represented in canonical timeline, not private ad hoc scripts |

## Reuse candidates checked on 2026-12-07

| Project | License reported by upstream | Useful part | Integration judgement |
|---|---|---|---|
| [OpenCut](https://github.com/OpenCut-app/OpenCut) | MIT | Timeline operations, media organization | Study modular editor patterns; avoid wholesale stack migration |
| [React Flow](https://github.com/xyflow/xyflow) | MIT | Selection, node interaction, viewport and connection handling | Good candidate for a later frontend rewrite; not a tiny patch to current DOM code |
| [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) | Apache-2.0 | Rational time and editorial interchange | Most useful first adapter; some custom badges/effects still need own metadata |
| [givemotion](https://github.com/givemotion/givemotion) | MIT | Code-authored intro graphics and deterministic renders | Optional compositing backend; verify OpenFilm migration/API compatibility before replacement |
| [LosslessCut](https://github.com/mifi/lossless-cut) | GPL-2.0 | Segment/cut/export handling | Architectural reference; do not copy into MIT release without assessing resulting license obligations |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | GPL-3.0 | Graph execution and job-state patterns | Use service/plugin boundary where appropriate; its inference graph is not an editorial timeline |

Exact code, asset and model licenses must be checked at the pinned commit when an integration is actually made. No third-party editor source was imported during this repair.

## Workflow-first product update

README and PRODUCT.md now center imported-media categorization, material-grounded reference/edit/music suggestions, graph creation and feedback-to-re-render. The private production film is not the GitHub showcase. See GITHUB_SHOWCASE.md and FEEDBACK_WORKFLOW.md. The music workflow remains explicitly partial.

Added direct feedback re-render and notes-only re-render, version-scoped input persistence, executable-change checks, request history and real-model browser verification. The right panel places the primary action below the player.
