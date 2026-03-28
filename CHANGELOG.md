# Changelog

## Unreleased

- Replaced the old browser echo-server example with a focused browser voice agent
  using Pipecat WebRTC and Deepgram.
- Added a minimal local text smoke test example.
- Fixed non-stream completions by consuming the Codex Responses stream, restoring
  Pipecat `run_inference()` support.
- Simplified the README and packaging around the repository's actual purpose: Codex auth
  in Pipecat.

## 0.1.0

- Initial community integration scaffold.
- Added Codex OAuth auth-file loading and refresh support.
- Added a Responses API compatibility adapter for Pipecat chat-completions flows.
- Added `OpenAICodexLLMService`.
- Added a browser/WebRTC example server and unit tests.
