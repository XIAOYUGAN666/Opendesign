import { create } from "zustand";

import type { ThemePreference } from "@/types/theme";

type ThemeStore = {
  readonly preference: ThemePreference;
  readonly setPreference: (preference: ThemePreference) => void;
};

export const useThemeStore = create<ThemeStore>((set) => ({
  preference: "system",
  setPreference: (preference) => set({ preference }),
}));
