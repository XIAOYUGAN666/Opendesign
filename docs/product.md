# Product

## Product statement

OpenDesign 是面向工程垂直领域的本地优先智能体工作台：把工程师的意图转化为可审查、可恢复、可验证的工程软件操作与结果。

## Who it serves

OpenDesign serves engineers and other technical specialists who work through domain software, standards, models, and evidence. It is intended for people who remain accountable for engineering decisions and need an agent to extend their capacity without obscuring what happened.

## Problems

- Engineering work is spread across specialist software, project context, standards, and repeated manual operations.
- Long-running work loses intent and evidence when it is reduced to isolated prompts or opaque automation.
- Software actions can be consequential, so speed without review, recovery, and verification is not trustworthy.
- Each engineering domain has different vocabulary and tools, but rebuilding the whole work environment for every domain does not scale.

## Value

OpenDesign provides one place to express an engineering objective, assemble the relevant context, use domain tools, supervise consequential actions, and retain evidence of the result. It aims to make complex work more continuous while keeping the engineer in control of decisions and acceptance.

## Principles

- Local first: keep software access and sensitive project context close to the engineer whenever practical.
- Evidence before confidence: distinguish a proposed action, an executed action, and a verified engineering result.
- Human accountability: make consequential operations inspectable and subject to explicit control.
- Recoverable work: preserve enough state and context to resume safely after interruption or failure.
- Domain depth through adapters: add engineering domains without redefining the workbench around one tool.
- Honest maturity: describe current capabilities separately from intended outcomes.

## Non-goals

- Replacing professional engineering judgment, sign-off, or regulatory responsibility.
- Claiming that generated text or a successful tool call proves an engineering result.
- Becoming a universal unattended automation system for arbitrary software.
- Defining the product around one engineering discipline, vendor, or current implementation method.
- Centralizing every project artifact when authoritative state already belongs to an engineering system.

## Vertical-domain validation

Each new vertical should validate the same product loop with real domain evidence: understand intent and context, discover the available software operations, review consequential changes, execute through the authoritative system, and verify postconditions. Structural engineering with RFEM is the first validation domain, not the permanent product boundary. A second vertical should test whether the workbench's boundaries and interaction model generalize without copying the first domain's workflow.

## Success signals

- Engineers can complete meaningful multi-step work while understanding which actions occurred and why.
- Interrupted or failed work can be resumed without guessing about external state.
- Consequential operations require appropriate review, and completed work includes verifiable postconditions.
- A new engineering vertical can reuse the workbench while keeping its own terminology, tool contracts, and source-of-truth system.
- Users choose the workbench for trustworthy engineering throughput, not merely for conversational output.
