import { createContext, useCallback, useContext } from "react";
import type { Locale, PresetId, Proto, Route } from "./types";
import { t3 } from "./i18n";

export interface V3Ctx { locale: Locale; preset: PresetId; proto: Proto; navigate: (r: Route) => void; }
export const V3Context = createContext<V3Ctx>({ locale: "en", preset: "personal", proto: "A", navigate: () => {} });
export const useV3 = () => useContext(V3Context);
/** Hook returning a bound translate function. */
export function useT() { const { locale } = useV3(); return useCallback((key: string, vars?: Record<string, string | number>) => t3(locale, key, vars), [locale]); }
