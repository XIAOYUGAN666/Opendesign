import type { WsConnectionState } from "../store/conversationStore";

type ConnectionBannerProps = {
  connection: WsConnectionState;
  recovered: boolean;
};

export default function ConnectionBanner({ connection, recovered }: ConnectionBannerProps) {
  if ((connection === "connected" || connection === "idle") && !recovered) {
    return null;
  }

  let message = "连接状态未知";
  if (connection === "connecting") {
    message = "正在建立事件连接...";
  } else if (connection === "reconnecting") {
    message = "连接中断，正在恢复事件流...";
  } else if (connection === "error") {
    message = "事件连接异常，请稍后重试";
  } else if (recovered) {
    message = "连接已恢复，缺失事件已补齐";
  }

  return (
    <div className="connection-banner" data-testid="connection-banner" role="status">
      {message}
    </div>
  );
}
