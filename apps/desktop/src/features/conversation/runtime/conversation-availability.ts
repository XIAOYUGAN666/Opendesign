import { createContext, useContext } from "react";

export type ConversationAvailability =
  | { readonly status: "unavailable"; readonly retry?: () => Promise<void> }
  | { readonly status: "ready" }
  | { readonly status: "degraded"; readonly retry: () => Promise<void> };

export const ConversationAvailabilityContext =
  createContext<ConversationAvailability | null>(null);

export function useConversationAvailability() {
  const availability = useContext(ConversationAvailabilityContext);

  if (!availability) {
    throw new Error(
      "useConversationAvailability must be used within ConversationRuntimeBoundary.",
    );
  }

  return availability;
}

export function useOptionalConversationAvailability() {
  return useContext(ConversationAvailabilityContext);
}
