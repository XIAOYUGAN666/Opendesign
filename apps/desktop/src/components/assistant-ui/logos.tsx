import * as React from "react";
import { SiDeepseek } from "react-icons/si";
import { RiOpenaiFill } from "react-icons/ri";

export function OpenAILogo(props: React.ComponentProps<typeof RiOpenaiFill>) {
  const { className, ...rest } = props;
  return (
    <RiOpenaiFill
      className={`size-4 shrink-0 text-foreground ${className ?? ""}`}
      {...rest}
    />
  );
}

export function DeepSeekLogo(props: React.ComponentProps<typeof SiDeepseek>) {
  const { className, ...rest } = props;
  return (
    <SiDeepseek
      className={`size-4 shrink-0 text-[#0d53fb] ${className ?? ""}`}
      {...rest}
    />
  );
}

