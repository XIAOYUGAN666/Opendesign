using System.Reflection;
using Xunit;

namespace RhinoMcpBridge.Tests;

public sealed class RequestContextTests
{
    [Fact]
    public void RequestContextIsAnImmutableSnapshotOfRhinoAndGrasshopperState()
    {
        using var native = NativeTestAssembly.Load();
        var contextType = native.Assembly.GetType(
            "RhinoMcpBridge.RequestContext",
            throwOnError: false
        );

        Assert.NotNull(contextType);
        Assert.True(contextType.IsSealed);
        var properties = contextType.GetProperties(
            BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance
        );
        var requiredProperties = new[]
        {
            "RhinoDocument",
            "GrasshopperDocument",
            "GrasshopperCanvas",
            "AbsoluteTolerance",
            "AngleToleranceRadians",
            "ModelUnitSystem",
            "RequestId",
            "CancellationToken",
        };

        Assert.All(requiredProperties, name => Assert.Contains(properties, property => property.Name == name));
        Assert.All(
            properties.Where(property => property.SetMethod is not null),
            property =>
                Assert.Contains(
                    typeof(System.Runtime.CompilerServices.IsExternalInit),
                    property.SetMethod!.ReturnParameter.GetRequiredCustomModifiers()
                )
        );
    }

    [Fact]
    public void RequestContextCaptureFactoryHasAReplaceableSourceForDocumentSwitchTests()
    {
        using var native = NativeTestAssembly.Load();
        var factoryType = native.Assembly.GetType(
            "RhinoMcpBridge.RequestContextFactory",
            throwOnError: false
        );

        Assert.NotNull(factoryType);
        Assert.NotNull(
            factoryType.GetMethod(
                "Capture",
                BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static
            )
        );
    }
}
