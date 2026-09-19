using System.Reflection;
using Xunit;

namespace RhinoMcpBridge.Tests;

public sealed class UndoPerceptionTests
{
    [Fact]
    public void NativeCommandPipelineAndSerializerExistForMutationAndPerceptionContracts()
    {
        using var native = NativeTestAssembly.Load();
        var pipelineType = native.Assembly.GetType(
            "RhinoMcpBridge.CommandExecutionPipeline",
            throwOnError: false
        );
        var serializerType = native.Assembly.GetType(
            "RhinoMcpBridge.Serializers.Serializer",
            throwOnError: false
        );

        Assert.NotNull(pipelineType);
        Assert.NotNull(serializerType);
        Assert.NotNull(
            pipelineType.GetMethod(
                "Execute",
                BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance
            )
        );
        Assert.NotNull(
            serializerType.GetMethod(
                "NormalizeNegativeZero",
                BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static
            )
        );
    }
}
