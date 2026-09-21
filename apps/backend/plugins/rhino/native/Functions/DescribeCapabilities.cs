using System.Text.Json;
using System.Globalization;

namespace RhinoMcpBridge.Functions;

internal static class DescribeCapabilities
{
    [McpCommand("describe_capabilities", ReadOnly = true, SupportsDryRun = false)]
    internal static object Describe(RequestContext context, JsonElement parameters)
    {
        var commands = new CommandRegistry().Commands
            .OrderBy(command => command.Name, StringComparer.Ordinal)
            .Select(command => new Dictionary<string, object?>
            {
                ["name"] = command.Name,
                ["read_only"] = command.ReadOnly,
                ["supports_dry_run"] = command.SupportsDryRun,
            }).ToArray();
        return new Dictionary<string, object?>
        {
            ["version"] = Rhino.RhinoApp.ExeVersion.ToString(CultureInfo.InvariantCulture),
            ["command_count"] = commands.Length,
            ["commands"] = commands,
            ["perception"] = true,
        };
    }
}
