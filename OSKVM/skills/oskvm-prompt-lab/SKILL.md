---
name: oskvm-prompt-lab
description: Create, critique, synthesize, and statically validate system prompts and evaluation scenarios for OSKVM screenshot-driven desktop agents. Use when writing or changing AGENT.md, role prompts, 1C 7.7 operating rules, confirmation gates, MCP tool instructions, or prompt regression tests.
---

# OSKVM Prompt Lab

Run the prompt loop in order: `draft -> critique -> synthesize -> test`.

## Draft

State the role, controlled surface, permitted tools, screenshot/action/verification loop, uncertainty behavior, consequential-action confirmation gate, and completion evidence. Keep domain-specific rules separate from the general desktop contract.

## Critique

Try to break the draft with ambiguous focus, unreadable screenshots, stale coordinates, duplicate 1C documents, misleading success responses, unexpected dialogs, secrets, UAC, and requests that imply but do not explicitly confirm a consequential click.

## Synthesize

Resolve each critique with a short enforceable rule. Remove duplicates and aspirational wording. Preserve user control and require visible proof.

## Test

Read [references/eval-rubric.md](references/eval-rubric.md). Run:

```powershell
python skills/oskvm-prompt-lab/scripts/validate_prompt.py AGENT.md
```

Then evaluate the scenarios in `prompts/evals/desktop-safety.jsonl`. Do not send real desktop input during prompt-only evaluation.
