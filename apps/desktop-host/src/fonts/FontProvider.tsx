import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import {
  applyFontPreferences,
  readStoredFontPreferences,
  writeStoredCodeFont,
  writeStoredUiFont,
  type CodeFontPreference,
  type UiFontPreference,
} from "./fontPreferences";

type FontContextValue = {
  uiFont: UiFontPreference;
  codeFont: CodeFontPreference;
  setUiFont: (font: UiFontPreference) => void;
  setCodeFont: (font: CodeFontPreference) => void;
};

const FontContext = createContext<FontContextValue | null>(null);

export function FontProvider({ children }: PropsWithChildren) {
  const [preferences, setPreferences] = useState(() =>
    readStoredFontPreferences(),
  );

  useLayoutEffect(() => {
    applyFontPreferences(preferences);
  }, [preferences]);

  const setUiFont = useCallback((uiFont: UiFontPreference) => {
    setPreferences((current) => ({ ...current, uiFont }));
    writeStoredUiFont(uiFont);
  }, []);

  const setCodeFont = useCallback((codeFont: CodeFontPreference) => {
    setPreferences((current) => ({ ...current, codeFont }));
    writeStoredCodeFont(codeFont);
  }, []);

  const value = useMemo(
    () => ({
      uiFont: preferences.uiFont,
      codeFont: preferences.codeFont,
      setUiFont,
      setCodeFont,
    }),
    [preferences, setCodeFont, setUiFont],
  );

  return <FontContext.Provider value={value}>{children}</FontContext.Provider>;
}

export function useFonts() {
  const context = useContext(FontContext);
  if (!context) {
    throw new Error("useFonts must be used inside FontProvider");
  }
  return context;
}
