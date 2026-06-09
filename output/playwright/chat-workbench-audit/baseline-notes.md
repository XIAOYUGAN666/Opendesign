# Chat Workbench Baseline Audit

Date: 2026-06-03

## Scope

Home chat workbench only: thread sidebar, conversation area, composer, run status, tool timeline, and persistent task board.

## Captured Screenshots

- `baseline-1440.png`: Desktop layout.
- `baseline-1024.png`: Narrow desktop/tablet layout.
- `baseline-768.png`: Tablet layout.
- `baseline-390.png`: Mobile layout.

## Findings

1. Desktop is generally healthy: the three-column workbench is readable, the composer stays visible, and the task board has clear scan structure.
2. At `768px`, the task board becomes a fixed right panel and covers roughly half of the conversation area. The composer remains partly visible but the main empty state is clipped.
3. At `390px`, the task board covers most of the screen, leaving only a sliver of the chat header and composer. This makes the primary task, sending a message, hard to reach.
4. The left thread sidebar is hidden below `820px` with no replacement entry point, so history and new-chat controls disappear on mobile.
5. The composer textarea has placeholder text but no visible or stable programmatic label.
6. Mixed interface copy such as `Workbench`, `Persistent Tasks`, `tools`, and `Owner` weakens the otherwise Chinese-first interface.

## Accessibility Risks

- Mobile users and keyboard users may lose access to session controls because the sidebar is hidden.
- The task board overlay can obscure the main region without a clear modal/backdrop relationship.
- Placeholder-only input labeling can be ambiguous for assistive technology.
- Screenshots alone cannot prove complete keyboard order or screen reader output; unit and browser checks are still needed.

## Final Screenshot Check

Final screenshots were captured after implementation:

- `final-1440.png`: Desktop remains a readable three-column workbench.
- `final-1024.png`: Narrow desktop remains stable.
- `final-768.png`: The task board defaults to a narrow rail and no longer covers the conversation or composer.
- `final-390.png`: The mobile view keeps the composer and quick tasks visible; the task board rail stays on the right without hiding primary controls.

Implemented mitigations:

- Mobile history entry point and sidebar drawer.
- Task board default collapse on narrow screens with stored user preference.
- Safe right padding for the fixed task rail.
- Stable textarea accessible name and auto-resize behavior.
- Empty-state quick tasks.
- Protected auto-scroll and a jump-to-bottom affordance.
- Readable object-shaped runtime errors.
- Raw tool input/output copy buttons.
