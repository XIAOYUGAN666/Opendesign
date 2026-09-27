"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function CatalogNav() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="插件页面导航"
      className="flex shrink-0 gap-1 border-b px-6 pt-2 lg:px-8"
    >
      {[
        { href: "/plugins", label: "插件" },
        { href: "/plugins/skills", label: "技能" },
      ].map((item) => (
        <Link
          key={item.href}
          aria-current={pathname === item.href ? "page" : undefined}
          className="border-b-2 border-transparent px-4 py-3 text-sm text-muted-foreground transition-colors hover:text-foreground aria-[current=page]:border-foreground aria-[current=page]:font-medium aria-[current=page]:text-foreground"
          href={item.href}
        >
          {item.label}
        </Link>
      ))}
    </nav>
  );
}
