import { Copy } from "lucide-react";
import { ActionBarPrimitive } from "@assistant-ui/react";

export function MessageActions() {
  return (
    <ActionBarPrimitive.Copy>
      <Copy aria-hidden="true" size={14} />
    </ActionBarPrimitive.Copy>
  );
}
