---
id: G-0041
title: ProvenanceQueryTests.RunCliCommand waits for the CLI with no timeout
status: open
---
## What's missing

`RunCliCommand` in `tests/FlowTime.Cli.Tests/Commands/ProvenanceQueryTests.cs` starts the CLI and waits for it with no bound. The output reads start at :87–88 with `ReadToEndAsync()` and no token, `await process.WaitForExitAsync();` at :90 takes no token, and :92 awaits both reads; nothing else in the method (:61–93) limits the wait. The class's four `artifacts list` tests (:103, :122, :142, :160) run the CLI through it.

Measured 2026-12-14 at 36e4d6f6 in this repository's devcontainer (Linux, runtime Microsoft.NETCore.App 9.0.21). `RunCliCommand` finds the CLI five `..` above the current directory, at `src/FlowTime.Cli/bin/<configuration>/net9.0/FlowTime.Cli.dll` (:63–71). A scratch net9.0 console app named `FlowTime.Cli`, whose whole program is `Thread.Sleep(TimeSpan.FromSeconds(20));`, was built into that path under a scratch tree. A scratch probe, run from five levels below that tree with the Release test assembly `tests/FlowTime.Cli.Tests/bin/Release/net9.0/FlowTime.Cli.Tests.dll` as its argument, called the method itself by reflection:

```csharp
var type = Assembly.LoadFrom(args[0]).GetType("FlowTime.Cli.Tests.Commands.ProvenanceQueryTests")!;
var tests = Activator.CreateInstance(type)!;
var runCli = type.GetMethod("RunCliCommand", BindingFlags.NonPublic | BindingFlags.Instance)!;
var sw = Stopwatch.StartNew();
await (Task)runCli.Invoke(tests, new object[] { "artifacts list" })!;
Console.WriteLine($"RunCliCommand returned after {sw.Elapsed.TotalSeconds:F1} s");
```

Expected, with no bound: the call returns only when the stand-in exits, after about 20 s. Observed:

```
RunCliCommand returned after 20.0 s
```

The run shows the wait lasts as long as the CLI runs; that the method has no bound at all rests on reading :61–93.

## Why it matters

These tests cannot report a hang in the CLI they check. If a change makes `artifacts list` hang, a run without `--blame-hang`, such as the VS Code `test` task (`dotnet test --nologo`, `.vscode/tasks.json:41`), never ends and names nothing. In CI, `--blame-hang-timeout 60s` aborts the CLI test step as a test-host crash that names the test running at the time, which VSTest says may or may not be the cause; the hang dump stays on the runner, since the workflow uploads none, and the assembly's remaining tests do not run. No such hang has been seen: at 36e4d6f6 the CLI test step passed (run 49297302911).

## Related

G-0040: `CliIntegrationTests.RunProcessAsync`, another test helper that launches the CLI.
