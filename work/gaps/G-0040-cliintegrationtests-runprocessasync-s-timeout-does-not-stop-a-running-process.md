---
id: G-0040
title: CliIntegrationTests.RunProcessAsync's timeout does not stop a running process
status: open
---
## What's missing

`RunProcessAsync` in `tests/FlowTime.Adapters.Synthetic.Tests/CliIntegrationTests.cs` starts a process with a timeout but reads its redirected output outside the timeout:

```csharp
var outputTask = process.StandardOutput.ReadToEndAsync();                                // :157
var errorTask = process.StandardError.ReadToEndAsync();                                  // :158
await Task.WhenAll(process.WaitForExitAsync(timeoutCts.Token), outputTask, errorTask);   // :163
```

The two reads take no token and finish only when the output closes, so `WhenAll` does not complete when the timeout fires. The `catch (OperationCanceledException)` at :165, which kills a process still running and throws `TimeoutException`, is reached only once both streams have closed. The helper backs both of the test's process calls: the CLI run at :21 (60 s) and the CLI build at :122 (180 s). At e410c898 the build runs only outside CI; under CI, `CliBuild.ThrowIfMissingInCi` throws instead.

Measured 2026-12-14 at e410c898 in this repository's devcontainer (Linux, runtime Microsoft.NETCore.App 9.0.21). A scratch net9.0 console program, run from the repository root because the helper finds the root from the current directory (:88), calls the helper itself by reflection from the Release test assembly with a 2-second timeout:

```csharp
var run = Assembly.LoadFrom("tests/FlowTime.Adapters.Synthetic.Tests/bin/Release/net9.0/FlowTime.Adapters.Synthetic.Tests.dll")
    .GetType("FlowTime.Adapters.Synthetic.Tests.CliIntegrationTests")!
    .GetMethod("RunProcessAsync", BindingFlags.NonPublic | BindingFlags.Static)!;
foreach (var script in new[] { "-c \"sleep 20\"", "-c \"sleep 20 & exit 0\"" })
{
    var sw = Stopwatch.StartNew();
    try { await (Task)run.Invoke(null, new object[] { "sh", script, TimeSpan.FromSeconds(2) })!; Console.WriteLine($"sh {script}: returned after {sw.Elapsed.TotalSeconds:F1} s"); }
    catch (Exception e) { Console.WriteLine($"sh {script}: threw {e.GetType().Name} after {sw.Elapsed.TotalSeconds:F1} s"); }
}
```

Expected: a `TimeoutException` after about 2 s for the first child, and the second bounded by the timeout as well. Observed:

```
sh -c "sleep 20": threw TimeoutException after 20.0 s
sh -c "sleep 20 & exit 0": returned after 20.0 s
```

The first child runs until it exits on its own; the second exits at once, but the background `sleep` it leaves keeps the output open for 20 s.

## Why it matters

A CLI run or CLI build that hangs inside `CanReadCliProducedArtifacts` is not stopped by the helper. A run without `--blame-hang`, such as the VS Code `test` task (`dotnet test --nologo`, `.vscode/tasks.json:41`), waits indefinitely instead of failing with the helper's `TimeoutException` naming the command. With `--blame-hang --blame-hang-timeout 60s`, as CI runs the tests, the hang guard ends the run instead; for the build's 180-second window it does so before the helper's timeout could fire even with this fixed.
