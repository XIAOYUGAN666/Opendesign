using System.Reflection;
using Xunit;

namespace RhinoMcpBridge.Tests;

public sealed class CommandRegistryTests
{
    [Fact]
    public void DispatchHandlersMatchTheProtocolExactlyOnce()
    {
        using var native = NativeTestAssembly.Load();
        var attributeType = native.Assembly.GetType(
            "RhinoMcpBridge.McpCommandAttribute",
            throwOnError: false
        );

        Assert.NotNull(attributeType);
        var handlers = native
            .Assembly
            .GetTypes()
            .SelectMany(type =>
                type.GetMethods(
                    BindingFlags.Public
                        | BindingFlags.NonPublic
                        | BindingFlags.Static
                        | BindingFlags.Instance
                )
            )
            .Select(method =>
                (
                    Method: method,
                    Attribute: method.GetCustomAttributes(attributeType, inherit: false)
                        .SingleOrDefault()
                )
            )
            .Where(entry => entry.Attribute is not null)
            .Select(entry =>
            {
                var name = attributeType
                    .GetProperty(
                        "CommandName",
                        BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance
                    )
                    ?.GetValue(entry.Attribute) as string;
                return (entry.Method, Name: name);
            })
            .ToArray();

        Assert.Equal(65, handlers.Length);
        Assert.All(handlers, handler => Assert.False(string.IsNullOrWhiteSpace(handler.Name)));
        Assert.Equal(65, handlers.Select(handler => handler.Name).Distinct().Count());
        Assert.Equal(
            native.ReadProtocolCommandNames().Order(StringComparer.Ordinal),
            handlers.Select(handler => handler.Name!).Order(StringComparer.Ordinal)
        );
        Assert.All(
            handlers,
            handler =>
                Assert.Contains("RequestContext", handler.Method.GetParameters().Select(p => p.ParameterType.Name))
        );
    }
}
