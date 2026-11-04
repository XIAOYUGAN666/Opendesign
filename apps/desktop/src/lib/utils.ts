import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// The custom typography utilities are font roles, not text colors.
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      "font-size": [
        "text-body",
        "text-body-large",
        "text-body-small",
        "text-heading-xxlarge",
        "text-heading-xlarge",
        "text-heading-large",
        "text-heading-medium",
        "text-heading-small",
        "text-heading-xsmall",
        "text-heading-xxsmall",
        "text-metric-large",
        "text-metric-medium",
        "text-metric-small",
        "text-code",
      ],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
