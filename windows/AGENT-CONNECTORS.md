# Renfield / Skydive: connect a speech-capable AI

The bridge is a local **MCP stdio server**. Any AI client that supports MCP tools can use the same PC-control surface. Speech recognition happens in the AI client; the bridge receives the transcript or tool call. This avoids binding the PC to one AI vendor.

## Safety model

- Read-only PC status and screenshots are available by default.
- Mouse, keyboard and application launch actions are disabled unless the user explicitly starts the bridge with `--enable-control`.
- Only named applications and a small hotkey allowlist are exposed.
- No arbitrary shell, PowerShell, script, URL, file deletion or process-kill tool is exposed.
- The MCP transport is stdio. It opens no LAN or public network listener.
- The existing Skydive Windows host remains a separate, opt-in remote-viewing service. Do not port-forward its port.

## Install

From the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv-agent
.\.venv-agent\Scripts\python.exe -m pip install -r windows\mcp-requirements.txt
```

Read-only mode:

```powershell
.\.venv-agent\Scripts\python.exe windows\agent_bridge.py
```

Enable allowlisted PC control only when you intend to use it:

```powershell
.\.venv-agent\Scripts\python.exe windows\agent_bridge.py --enable-control
```

Keep this process running while the AI client is connected. Stop it to revoke the session.

## MCP client configuration

Add a server entry to the AI client's MCP configuration. Use the absolute path to this repository.

```json
{
  "mcpServers": {
    "skydive-renfield": {
      "command": "C:\\path\\to\\python.exe",
      "args": [
        "C:\\path\\to\\jdogSkydive-Mobile\\windows\\agent_bridge.py",
        "--enable-control"
      ]
    }
  }
}
```

Use the virtual-environment Python executable shown in the install section. Omit `--enable-control` for read-only mode. Restart the AI client after editing its MCP configuration.

The exact configuration file and approval UX vary by client. Do not paste API keys or private credentials into this file.

## Spoken command examples

A speech-enabled AI client can transcribe and call the bridge tools:

- "What's on my PC?" → `pc_status` then `capture_screen`
- "Open Calculator" → `open_allowed_app("calculator")`
- "Show desktop" → `press_allowed_hotkey(["win", "d"])`
- "Type this into the focused window: hello" → `type_text("hello")`

The client should read back the proposed action and request confirmation before typing into a focused window or clicking. The bridge's allowlist is a second safety boundary, not a substitute for the AI client's confirmation UI.

## Phone control and current boundary

This bridge controls the Windows desktop. The Android companion already provides authenticated desktop viewing, pointer control and a phone-microphone transport for the supported Skydive host. The experimental Windows host currently discards incoming audio and does not yet expose Android Accessibility or Shizuku actions. Therefore **this commit does not claim voice control of Android itself or phone-mic-to-Windows speech recognition**.

The next integration slice is to add a native Android speech-command panel and a separately permissioned Android device adapter (Accessibility/intent actions, with Shizuku optional). Android OS permissions and explicit user confirmation remain required. The Windows MCP bridge is the reusable PC adapter for any AI that supports MCP.
