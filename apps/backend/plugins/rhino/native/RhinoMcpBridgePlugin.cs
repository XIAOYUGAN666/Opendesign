using Rhino.PlugIns;

namespace RhinoMcpBridge;

public sealed class RhinoMcpBridgePlugin : PlugIn
{
    public RhinoMcpBridgePlugin()
    {
        Instance = this;
    }

    public static RhinoMcpBridgePlugin? Instance { get; private set; }

    public override PlugInLoadTime LoadTime => PlugInLoadTime.AtStartup;

    protected override LoadReturnCode OnLoad(ref string errorMessage)
    {
        return LoadReturnCode.Success;
    }
}
