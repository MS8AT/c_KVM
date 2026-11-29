# OSKVM MCP contract

The bridge preserves the two NanoKVM tools:

- `kvm_screenshot`: optional `width`, `height`, `quality`; returns text, a JPEG image block, and capture metadata.
- `kvm_actions`: accepts `actions`, an ordered array of action objects.

Supported actions:

```json
{"action":"move","x":0.5,"y":0.5}
{"action":"click","x":0.5,"y":0.5,"button":"left"}
{"action":"type","text":"example"}
{"action":"hotkey","keys":["CTRL","S"]}
{"action":"scroll","direction":"down","amount":3}
{"action":"drag","from":{"x":0.2,"y":0.4},"to":{"x":0.8,"y":0.4}}
{"action":"wait","duration_ms":500}
```

## Runtime limits

- One batch can contain at most 32 actions; the skill deliberately uses five or fewer.
- `type` accepts 1-4000 Unicode characters.
- `wait` accepts 0-10000 milliseconds.
- Screenshot `width` is 1-4096, `height` is 0-2160, and JPEG `quality` is 1-100.
- Mouse buttons are `left`, `right`, or `middle`.
- Scrolling accepts `up` or `down` with an amount from 1 to 100.

The bridge does not expose double-click, clipboard, OCR, window selection, application launch, or shell execution as separate actions. Do not invent unsupported actions.

## Coordinate and evidence rules

Coordinates cover the complete Windows virtual desktop, including all monitors. The screenshot metadata contains source and capture dimensions. Normalized coordinates must be calculated from the most recent complete screenshot, not an old screenshot or a cropped display assumption.

`kvm_actions` returns only the number of input actions sent and their duration. A tool response can contain `isError` while the JSON-RPC request itself succeeded. Always inspect the content and then take a verification screenshot.

The Windows bridge types Unicode with `SendInput`. This does not prove that the physical NanoKVM HID character map supports the same characters.

## Bridge boundary

The bridge must run in the interactive Windows session. It cannot operate a locked screen or UAC Secure Desktop. Input is disabled by default and is enabled only when the operator starts `Start-DesktopBridge.ps1 -AllowInput`.

The default endpoint is `http://127.0.0.1:8788/mcp`. LAN listening is an explicit higher-risk operator choice, not a normal skill action.

The HTTP endpoint is `/mcp` and requires `X-Desktop-Bridge-Token`. Never print or copy that token into prompts, logs, or reports.
