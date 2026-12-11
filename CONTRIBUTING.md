# Contributing

Use synthetic or explicitly licensed media in tests. Never commit personal footage, account tokens, model weights or exported client work.

Run the unittest suite and JS syntax checks before proposing changes. Bug reports should contain a small project JSON, generated/reusable media, exact source/expected output duration, FFmpeg version and observed result.

Changes to audio must state which samples/time ranges can change. Voice cleanup, speed changes and loudness normalization must remain opt-in. Changes to approved music must never silently loop or replace its source. Color changes require tagged HDR/SDR export regression coverage.

Preserve the last successful render on failure, and retain source metadata for timestamp feedback. For external code, pin its origin commit, include license/NOTICE and explain why adding a dependency is better than duplicating it.
