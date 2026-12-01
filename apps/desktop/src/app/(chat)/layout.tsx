import type { ComponentProps } from "react";

import { ChatLayout } from "@/features/chat/components/chat-layout";

export default function Layout(props: ComponentProps<typeof ChatLayout>) {
  return <ChatLayout {...props} />;
}
