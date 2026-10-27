# Native Agent HTTP fixture

On Windows with the repository Desktop dependencies, Visual Studio C++ build tools,
Windows SDK and WebView2 installed, run from `apps/desktop`:

```powershell
node scripts/native-agent-http.mjs
```

The runner bundles the actual fetch adapter and official LangGraph SDK into a
fixture page. A real, hidden Tauri WebView uses the production lifecycle status
and four HTTP IPC handlers against an owned loopback server. Six SSE responses
remain open while twenty history/state pairs (about 64 KiB per response) load
through the SDK. A 150,003-byte binary response and cancellation cleanup are
checked as well. The server requires the Core-injected fixture UI bearer, counts
unexpected routes and browser-originated Agent HTTP requests, and verifies all
streams close. Results include each pair's latency, P50/P95/max and separate
WebView startup versus compilation/preparation times.

Use the runtime/UI mode for persisted thread selection and loading pages:

```powershell
node scripts/native-agent-http.mjs --ui --dataset dense
# Explicitly retain diagnostics and the executable for review or reuse:
node scripts/native-agent-http.mjs --ui --dataset dense --keep-artifacts
# Skip Cargo using an executable from a retained run:
node scripts/native-agent-http.mjs --ui --dataset dense --reuse-executable <owned-fixture-executable>
```

Runtime/UI mode mounts production `ApiServerProvider`, `PluginRuntimeProvider`,
`MyAssistantProvider` and `MyAssistant`. Its single product runtime owns retained
runs, task recovery, approval reconciliation and Workspace execution readiness.
The real Thread composes root assistant messages, run activity, Markdown, tools,
source presentation and composer. Controls only select threads and observe that
existing runtime. The installed assistant-ui has no public legacy runtime hook;
controls use its internal accessor only for retained background-thread inspection.

The owned server supplies synthetic catalog, readiness, checkpoint, END and Agent
Protocol v2 responses. Test-only Tauri commands return synthetic API status,
permission profile and empty plugin/skill catalogs. Six official runtimes remain
running and receive message deltas while twenty distinct persisted threads load.
Twenty revisits retain those same runtimes. Every dense selection must render 200
production message roots with matching first/last content and ready Workspace
execution. History, state, END and readiness reads are counted separately,
including warm deltas. Warm history/state counts must be zero. END and readiness
remain authoritative fresh checks; their counts are not assumed zero. Optional
already-started history reads settle before the warm interval.

An additional cold-cancel thread has a 400 ms state response. Controls wait until
its first state request starts, wait approximately 50 ms, then select an already
loaded thread and confirm the server saw the original state read cancelled.
Returning to that cold thread must repair its official SDK hydration. A subsequent
B-to-A revisit must add no state/history GET, show no failure phase, still perform
END/readiness verification and submit no run/approval/END mutation. Per-thread
counts and observed phases are retained in `coldCancel`; this case does not reuse
the slow/timeout threads or change the forty-selection timing interval.

Separate threads exercise a pending approval with authoritative state/END reads,
and a completed tool result, Markdown and linked source citation. A 350 ms read
and a 12 s read exercise loading and the ten-second failure page, with no minimum
loading display duration. Existing product skill catalog browser requests are
counted separately; history/state/END/readiness routes must use native HTTP.

The explicit `native-http-test` Cargo feature includes this ignored harness only
under `cfg(test)`. It starts no real API, Agent, Provider or model and accesses no
business data. Runtime/UI mode covers the product assistant composition with
synthetic services; it omits the Next route, sidebar and title bar. Neither mode
proves graph compilation, live model/Provider behavior, real pending engineering
operations or production installation. Product acceptance additionally requires
measurement in the user's real Tauri application.

The compiled test executable is copied to an owner-marked direct temporary
directory. The copy receives the standard Common Controls v6 manifest required
by native dialogs, and the WebView uses a fresh data directory under the same
root. The runner neither builds over nor controls a running `desktop.exe`.
Only its own window exits. Results are printed to stdout. On normal or error
exit, the runner removes its temporary directory after validating the canonical
temporary parent, directory prefix and ownership marker. `--keep-artifacts`
explicitly retains the directory and `result.json` for review or executable reuse;
without it `fixtureRoot` is null. A forced process termination may prevent cleanup.

Earlier dense runtime/UI results used a simplified paragraph transcript and
omitted the product Workspace execution provider and approval task runtime. Those
latencies do not validate the current composition and must not be cited as
product acceptance. Current full-composition results are printed by the runner;
report actual failures and timings without substituting earlier
simplified measurements.
