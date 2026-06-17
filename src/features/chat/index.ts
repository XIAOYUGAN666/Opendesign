export const CHAT_FEATURE_ID = "chat";

export type ChatFeatureMeta = {
  id: typeof CHAT_FEATURE_ID;
  enabled: boolean;
};

export function getChatFeatureMeta(): ChatFeatureMeta {
  return {
    id: CHAT_FEATURE_ID,
    enabled: true,
  };
}

export { ChatLayout } from "./ChatLayout";
