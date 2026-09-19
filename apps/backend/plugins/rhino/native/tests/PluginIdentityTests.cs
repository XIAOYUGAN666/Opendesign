using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Runtime.CompilerServices;
using Xunit;

namespace RhinoMcpBridge.Tests;

public sealed class PluginIdentityTests
{
    private const string ExpectedAssemblyName = "RhinoMcpBridge";
    private const string ExpectedVersion = "0.1.0.0";
    private const string ExpectedGuid = "74a1e8f4-1134-4686-a3e5-ee8bf393dec9";
    private const string ExpectedLoadTime = "AtStartup";

    [Fact]
    public void BothRhino8TargetsHaveTheSamePermanentPluginIdentity()
    {
        var nativeRoot = FindNativeRoot().FullName;
        var identities = new[] { "net48", "net8.0" }
            .Select(target => ReadIdentity(
                Path.Combine(
                    nativeRoot,
                    "bin",
                    "Release",
                    target,
                    $"{ExpectedAssemblyName}.rhp"
                )
            ))
            .ToArray();

        Assert.Equal(2, identities.Length);
        foreach (var identity in identities)
        {
            Assert.Equal(ExpectedAssemblyName, identity.Name);
            Assert.Equal(ExpectedVersion, identity.Version);
            Assert.Equal(ExpectedGuid, identity.Guid);
            Assert.Equal(ExpectedLoadTime, identity.LoadTime);
        }

        Assert.Equal(identities[0], identities[1]);
    }

    private static DirectoryInfo FindNativeRoot()
    {
        for (
            DirectoryInfo? directory = new(AppContext.BaseDirectory);
            directory is not null;
            directory = directory.Parent
        )
        {
            if (File.Exists(Path.Combine(directory.FullName, "RhinoMcpBridge.sln")))
            {
                return directory;
            }
        }

        throw new DirectoryNotFoundException(
            "Could not locate RhinoMcpBridge.sln above the test output directory."
        );
    }

    private static PluginIdentity ReadIdentity(string assemblyPath)
    {
        Assert.True(File.Exists(assemblyPath), $"Missing target assembly: {assemblyPath}");

        var context = new AssemblyLoadContext(
            $"RhinoMcpBridge-{Path.GetFileName(Path.GetDirectoryName(assemblyPath))}",
            isCollectible: true
        );
        context.Resolving += (loadContext, name) =>
        {
            var dependencyPath = Path.Combine(AppContext.BaseDirectory, $"{name.Name}.dll");
            return File.Exists(dependencyPath)
                ? loadContext.LoadFromAssemblyPath(dependencyPath)
                : null;
        };

        try
        {
            var assembly = context.LoadFromAssemblyPath(assemblyPath);
            var guid = assembly.GetCustomAttribute<GuidAttribute>()?.Value;
            var pluginType = assembly.GetType(
                "RhinoMcpBridge.RhinoMcpBridgePlugin",
                throwOnError: true
            )!;
            var loadTime = pluginType
                .GetProperty("LoadTime", BindingFlags.Public | BindingFlags.Instance)
                ?.GetValue(RuntimeHelpers.GetUninitializedObject(pluginType))
                ?.ToString();
            var name = assembly.GetName();

            return new PluginIdentity(
                name.Name,
                name.Version?.ToString(),
                guid,
                loadTime
            );
        }
        finally
        {
            context.Unload();
        }
    }

    private sealed record PluginIdentity(
        string? Name,
        string? Version,
        string? Guid,
        string? LoadTime
    );
}
