using System.Reflection;
using System.Runtime.Loader;
using System.Text.Json;
using Xunit;

namespace RhinoMcpBridge.Tests;

internal sealed class NativeTestAssembly : IDisposable
{
    private readonly AssemblyLoadContext _loadContext;

    private NativeTestAssembly(Assembly assembly, AssemblyLoadContext loadContext)
    {
        Assembly = assembly;
        _loadContext = loadContext;
    }

    public Assembly Assembly { get; }

    public string PluginRoot { get; private init; } = string.Empty;

    public static NativeTestAssembly Load()
    {
        var nativeRoot = FindNativeRoot();
        var pluginRoot = nativeRoot.Parent?.FullName
            ?? throw new DirectoryNotFoundException("Could not locate the plug-in root.");
        var assemblyPath = Path.Combine(
            nativeRoot.FullName,
            "bin",
            "Release",
            "net8.0",
            "RhinoMcpBridge.rhp"
        );
        Assert.True(File.Exists(assemblyPath), $"Missing native target: {assemblyPath}");

        var loadContext = new AssemblyLoadContext(
            $"RhinoMcpBridge-tests-{Guid.NewGuid():N}",
            isCollectible: true
        );
        loadContext.Resolving += (_, name) =>
        {
            var dependencyPath = Path.Combine(AppContext.BaseDirectory, $"{name.Name}.dll");
            return File.Exists(dependencyPath)
                ? loadContext.LoadFromAssemblyPath(dependencyPath)
                : null;
        };

        return new NativeTestAssembly(
            loadContext.LoadFromAssemblyPath(assemblyPath),
            loadContext
        ) { PluginRoot = pluginRoot };
    }

    public HashSet<string> ReadProtocolCommandNames()
    {
        var protocolPath = Path.Combine(PluginRoot, "contracts", "protocol.json");
        using var document = JsonDocument.Parse(File.ReadAllText(protocolPath));
        return document
            .RootElement
            .GetProperty("$defs")
            .GetProperty("command")
            .GetProperty("properties")
            .GetProperty("type")
            .GetProperty("enum")
            .EnumerateArray()
            .Select(value => value.GetString()!)
            .ToHashSet(StringComparer.Ordinal);
    }

    public void Dispose() => _loadContext.Unload();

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
}
