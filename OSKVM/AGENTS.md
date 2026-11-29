# OSKVM Agent Guide

OSKVM reuses the NanoKVM `kvm_screenshot` and `kvm_actions` contract while replacing hardware capture/HID with an interactive Windows development bridge.

Use the role prompts in `agents/` for prompt work. Run them in this order: prompt author, independent safety critic, prompt synthesizer, scenario tester. Agents performing prompt evaluation must not send desktop input.

Use `skills/oskvm-control` for real screenshot-driven work and `skills/oskvm-prompt-lab` for prompt creation or validation. Preserve the confirmation gate for posting, deletion, sending, signing, payments, UAC, and other consequential controls.

Validate changes with `scripts/Test-OSKVM.ps1`. Start the bridge without `-AllowInput` for all infrastructure checks. Enable input only after screenshot verification and only in an interactive non-administrator session.

Never store model keys or the bridge token in tracked files. Runtime state belongs under `.runtime/`.
