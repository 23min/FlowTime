namespace FlowTime.Tests.Support;

/// <summary>
/// Locates the CLI that a solution build produced under the calling test project's own configuration and
/// framework, so a test reads the CLI that is already built instead of building another copy.
/// </summary>
public static class CliBuild
{
    /// <summary>
    /// The configuration and framework the calling test project was built in, read from the directory it runs
    /// from: bin/&lt;configuration&gt;/&lt;framework&gt;/.
    /// </summary>
    public static (string Configuration, string Framework) TestBuild
    {
        get
        {
            var output = new DirectoryInfo(AppContext.BaseDirectory.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
            return (output.Parent!.Name, output.Name);
        }
    }

    /// <summary>The CLI's DLL under the same configuration and framework as the calling test project.</summary>
    public static string DllPath(string repoRoot)
    {
        var (configuration, framework) = TestBuild;
        return Path.Combine(repoRoot, "src", "FlowTime.Cli", "bin", configuration, framework, "FlowTime.Cli.dll");
    }

    /// <summary>
    /// Throws when the CLI is missing under CI. CI builds the solution before it runs tests, so a missing CLI
    /// there means the path is wrong, and a build started from inside a test can hang the test host.
    /// </summary>
    public static void ThrowIfMissingInCi(string cliDll)
    {
        if (!File.Exists(cliDll) && string.Equals(Environment.GetEnvironmentVariable("CI"), "true", StringComparison.OrdinalIgnoreCase))
        {
            throw new FileNotFoundException($"CLI not built at {cliDll}; CI builds the solution before running tests.", cliDll);
        }
    }
}
