import type { Metadata } from "next";
import type { ReactNode } from "react";

import { DesktopClientRoot } from "@/app/_bootstrap/desktop-client-root";
import "@/app/globals.css";

export const metadata: Metadata = {
  title: "OpenDesign",
  description: "OpenDesign 本地优先智能体工作台",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <body>
        <DesktopClientRoot>{children}</DesktopClientRoot>
      </body>
    </html>
  );
}
