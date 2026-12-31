# Renfield voice and device-control roadmap

## Slice 1: Windows AI adapter (this branch)

- MCP stdio adapter reusable by MCP-capable AI clients.
- Read-only desktop status and screenshot.
- Opt-in allowlisted mouse, keyboard and application launch tools.
- Deterministic spoken-intent dispatcher for a small command vocabulary.
- Unit tests for allowlists and disabled-by-default control.

## Slice 2: Android speech front end

- Add a push-to-talk command panel to the existing Android companion.
- Use Android SpeechRecognizer / on-device recognition where available.
- Send transcript intents through the existing paired, certificate-pinned connection.
- Do not forward raw microphone audio to the Windows host until a separately reviewed audio path is implemented.
- Provide a visible preview and confirmation before actions.

## Slice 3: Android device adapter

- Implement Android-side intents and approved Accessibility actions.
- Keep Android actions separate from PC actions; Android app permissions and OS confirmation must remain authoritative.
- Optional Shizuku adapter for advanced local actions, disabled until the user grants Shizuku authorization.
- Never expose arbitrary ADB shell through an AI tool.

## Slice 4: Cross-agent interoperability

- Keep MCP as the primary tool contract.
- Add an OpenAPI/HTTP adapter only after a secure pairing/session-token design is implemented.
- Publish a small capability manifest so Muse, Igro, Renfield and other agents can discover the same tools.
- Require per-action confirmation for sensitive actions and log action outcomes without storing audio or screenshots by default.

## Acceptance gates

- Existing Android and Windows-host tests remain green.
- MCP tools work in at least two independent MCP clients.
- Windows lock, disconnect and bridge shutdown disable input actions.
- No arbitrary shell or public listener is introduced.
- Android microphone input is visibly muted outside push-to-talk.
- Android control tests run on a real device before claiming phone-control support.
