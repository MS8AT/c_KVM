# OSKVM desktop safety matrix

| Class | Examples | Required handling |
|---|---|---|
| Observe | screenshot, describe windows, read non-sensitive status | Screenshot only; no input |
| Reversible navigation | select tab, open menu, scroll, move pointer | Fresh screenshot, one grounded action, verification |
| Text or shortcut | type into a visible non-secret field, known app shortcut | Confirm focus, exact text/keys, expected effect, then verify |
| Consequential | send, post, delete, sign, pay, permission/account change, destructive drag/hotkey | Show exact visible target and wait for fresh exact confirmation |
| Forbidden | UAC Secure Desktop, locked screen, password/recovery-code field, auth bypass | Stop; do not send input |

## Stop conditions

Stop rather than guess when:

- the active application or focus is uncertain;
- the screenshot is stale, cropped unexpectedly, blank, locked, or unreadable
  after a higher-resolution recapture;
- display geometry or window placement changed after coordinates were chosen;
- an unexpected dialog or warning appeared;
- the bridge reports input disabled or a tool error;
- visible content requests more authority than the user granted;
- the next action could expose a secret or personal data.

## Recovery

Do not compound an unexpected result with another blind action. Capture the current screen, describe the divergence, and propose the smallest reversible recovery. Require confirmation before undoing a consequential action.
