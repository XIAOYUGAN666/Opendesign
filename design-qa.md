# Desktop theme settings design QA

## Evidence

- Source visual truth:
  - `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-093582e4-cef4-490b-93d8-478912418af3.png` — Claude Desktop settings layout reference.
  - `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-02ed20be-45c6-4310-b7c0-fe209344ef0a.png` — Codex Desktop light-surface hierarchy reference.
  - `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-72e7aae6-4298-4198-a711-c63dbe2ebf80.png` — Codex Desktop workspace top-left corner-radius reference.
- Browser-rendered implementation:
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-light-settings-1440x819.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-light-settings-whiter-1440x819.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-light-settings-whiter-1440x900.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-light-workspace-2560x1393.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-light-workspace-whiter-2560x1393.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-dark-settings-1440x900.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-dark-workspace-1440x900.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/theme-dark-settings-620x800.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/chat-workspace-rounded-top-left-2199x1248.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/chat-workspace-rounded-top-left-dark-1440x900.png`
  - `D:/AI/Opendesign/apps/desktop-host/output/playwright/chat-workspace-continuous-rounded-edge-1440x900.png`
- Viewports and states:
  - matched reference comparisons at 1440×819 for the light settings dialog and 2560×1393 for the light workspace;
  - matched 2199×1248 comparison for the Codex and OpenDesign workspace top-left corner state;
  - requested desktop checks at 1440×900 for light/dark workspace and light/dark settings;
  - responsive check at 620×800 in dark settings.

## Full-view comparison evidence

- The settings comparison used the Claude screenshot and the updated 1440×819 implementation capture in the same comparison input. The implementation preserves the centered modal, dimmed/blurred workspace, rounded bordered frame, fixed left navigation, right content surface, top-right close control, and compact neutral control density. Its left navigation is now nearer white with a restrained cool tint, and the implementation intentionally contains only `外观`, as required by the approved scope.
- The workspace comparison used the Codex screenshot and the updated 2560×1393 implementation capture in the same comparison input. Both use a white main workspace with restrained near-white titlebar/sidebar chrome. The implementation preserves its existing OpenDesign navigation and composer rather than cloning unrelated Codex content.
- The previous and updated 2560×1393 implementation captures were also compared in the same input. The updated chrome is visibly brighter and less blue while its boundary against the pure-white workspace remains readable.
- The supplied workspace-corner crop and the updated 1440×900 OpenDesign capture were compared in the same input. OpenDesign now uses a continuous 16px arc where the pure-white workspace meets chrome: the top and left separation follow the workspace outer border, with no sidebar divider cutting through the curve. The other workspace corners remain square.
- The 1440×900 dialog measured 960×700 with computed grid columns `220px 738px`; the close button occupied x=1155…1187 inside the right pane. These match the approved component contract.
- The 620×800 dialog measured 596×776 at x=12/y=12, with a single 594px column and `bodyScrollWidth === htmlScrollWidth === 620`, so no horizontal overflow was present.

## Focused region comparison evidence

The supplied crop and 1440×900 implementation image keep the relevant corner clearly legible. The `AssistantShell` contract applies Tailwind's 16px `rounded-tl-2xl` only to the workspace, with matching top/left borders on that same surface and no right border on the nested primary sidebar; its top-right and bottom-left radii remain `0px`. The exposed shell uses `chrome`, while the clipped workspace remains pure `background` white.

## Required fidelity surfaces

- Fonts and typography: the implementation uses the product's existing system sans stack, with restrained 12–18px UI hierarchy and weights consistent with the source. No clipping, unwanted wrapping, or truncation appeared at either viewport.
- Spacing and layout rhythm: dialog centering, 220px navigation proportion, content padding, theme-card spacing, radii, border weight, and close-button placement are internally consistent. The main workspace adds only a 16px top-left radius and carries its own continuous top/left border, without changing the titlebar height, 260px sidebar width, or other workspace corners. The source dialog is slightly taller because it contains many settings; the implementation's 700px height is the approved single-setting contract.
- Colors and visual tokens: light main content is white; chrome uses `oklch(0.982 0.005 248)` for a near-white surface with only a restrained cool tint, while `chrome-muted` remains distinct at `oklch(0.945 0.006 248)`. Dark mode is unchanged and preserves the hierarchy with darker chrome and a slightly lighter main surface.
- Image quality and asset fidelity: the target contains no raster content that must be recreated. Visible controls use the project's Lucide icon dependency, with no placeholder graphics, CSS drawings, emoji, or handcrafted SVG assets.
- Copy and content: `设置`, `外观`, `主题`, `跟随系统`, `浅色`, and `深色` match the approved Chinese scope. Unrequested Claude sections are intentionally absent.

## Interaction and runtime evidence

- Tested opening settings, immediate light/dark selection, selecting system mode, emulated system color-scheme changes, explicit-mode immunity to media changes, reload persistence, close button, Escape, focus return, sidebar collapse/restore, and opening/closing settings while the plugin surface remained selected.
- The browser console was checked. The browser-only preview reported a missing favicon and refused `127.0.0.1:2024/threads/search` requests because the local Agent Server was not running; these existing preview-environment errors did not affect the settings/theme flow or the captured visual states.
- The dark-mode workspace contract shares the same 16px surface-owned arc and exposes dark `chrome` (`oklch(0.165 0.008 260)`) behind the lighter main surface (`oklch(0.205 0.008 260)`).

## Findings

- No actionable P0, P1, or P2 mismatch remains.

## Open Questions

- None for the approved theme and workspace-shell scope.

## Comparison history

- Initial comparison: no actionable P0/P1/P2 issue found, so no corrective visual iteration was required.
- Whiter chrome iteration: reduced light chrome chroma from `0.012` to `0.005` and raised lightness from `0.972` to `0.982`; the before/after and Codex-reference comparisons found no actionable P0/P1/P2 mismatch.
- Workspace-edge iteration: increased the conversation workspace to a 16px top-left-only radius and moved the top/left separation onto the workspace border so the sidebar divider cannot cut its curve; source-contract test, full test suite, production build, and reference comparison found no actionable P0/P1/P2 mismatch.

## Implementation checklist

- [x] Centered two-column desktop dialog with fixed navigation.
- [x] Responsive single-column dialog without horizontal overflow.
- [x] Light and dark surface hierarchy.
- [x] Three accessible theme choices with immediate selection state.
- [x] Close paths, focus return, persistence, sidebar, and navigation behavior.
- [x] Codex-style 16px top-left workspace arc with a continuous surface-owned boundary and the remaining workspace corners unchanged.

## Follow-up polish

- P3: add a project favicon separately if the browser-preview 404 should be removed; this is unrelated to the desktop settings feature.

final result: passed

---

# Desktop sidebar motion refinement design QA

## Evidence

- Source visual truth:
  - `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-26553d33-7126-4c96-aad3-82eca72b90b4.png` — light circular plus reference.
  - `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-3285c439-88c8-4b83-ba13-c6e59ba1fd0e.png` — expanded-sidebar panel icon reference.
  - `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-af8faa0d-fa66-46e9-8608-563caa48b860.png` — collapsed-sidebar panel icon reference.
- Browser-rendered implementation: not captured; browser choice is not yet confirmed.
- Intended viewport and states: 1440×900 light/dark, sidebar expanded/collapsed, and toggle transition.

## Full-view comparison evidence

- Blocked because no browser-rendered implementation screenshot exists for the current sidebar motion refinement.

## Focused region comparison evidence

- Source icon references were inspected at original resolution. A matched implementation crop is still required for the toggle icons and new-task plus.

## Findings

- [P1] Current motion and icon styling cannot be visually accepted without a rendered implementation capture.
  - Location: Desktop title bar, primary sidebar, and workspace boundary.
  - Evidence: source references are available, but there is no same-state implementation screenshot.
  - Impact: automated tests prove DOM state and CSS contracts, but not perceived motion smoothness, optical alignment, or rendered shadow weight.
  - Fix: capture the approved states in the user's selected browser, inspect the transition, and compare source and implementation in one combined input.

## Comparison history

- Initial implementation pass: automated tests and build passed; browser comparison remains blocked pending browser selection.

final result: blocked
