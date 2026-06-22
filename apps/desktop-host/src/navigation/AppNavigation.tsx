import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useReducer,
  type PropsWithChildren,
} from "react";

export type AppLocation =
  | { surface: "chat"; threadId?: string }
  | { surface: "plugins"; pluginId?: string };

type NavigationState = {
  location: AppLocation;
  past: AppLocation[];
  future: AppLocation[];
  sidebarOpen: boolean;
};

type NavigationAction =
  | { type: "navigate"; location: AppLocation }
  | { type: "back" }
  | { type: "forward" }
  | { type: "toggleSidebar" };

type AppNavigationContextValue = {
  location: AppLocation;
  sidebarOpen: boolean;
  canGoBack: boolean;
  canGoForward: boolean;
  openChat: (threadId?: string) => void;
  openPlugin: (pluginId?: string) => void;
  goBack: () => void;
  goForward: () => void;
  toggleSidebar: () => void;
};

const initialState: NavigationState = {
  location: { surface: "chat" },
  past: [],
  future: [],
  sidebarOpen: true,
};

const AppNavigationContext =
  createContext<AppNavigationContextValue | null>(null);

export function AppNavigationProvider({ children }: PropsWithChildren) {
  const [state, dispatch] = useReducer(navigationReducer, initialState);

  const openChat = useCallback((threadId?: string) => {
    dispatch({
      type: "navigate",
      location: threadId ? { surface: "chat", threadId } : { surface: "chat" },
    });
  }, []);

  const openPlugin = useCallback((pluginId?: string) => {
    dispatch({
      type: "navigate",
      location: pluginId
        ? { surface: "plugins", pluginId }
        : { surface: "plugins" },
    });
  }, []);

  const value = useMemo<AppNavigationContextValue>(
    () => ({
      location: state.location,
      sidebarOpen: state.sidebarOpen,
      canGoBack: state.past.length > 0,
      canGoForward: state.future.length > 0,
      openChat,
      openPlugin,
      goBack: () => dispatch({ type: "back" }),
      goForward: () => dispatch({ type: "forward" }),
      toggleSidebar: () => dispatch({ type: "toggleSidebar" }),
    }),
    [openChat, openPlugin, state],
  );

  return (
    <AppNavigationContext.Provider value={value}>
      {children}
    </AppNavigationContext.Provider>
  );
}

export function useAppNavigation() {
  const context = useContext(AppNavigationContext);
  if (!context) {
    throw new Error("useAppNavigation must be used inside AppNavigationProvider");
  }
  return context;
}

function navigationReducer(
  state: NavigationState,
  action: NavigationAction,
): NavigationState {
  switch (action.type) {
    case "navigate":
      if (sameLocation(state.location, action.location)) return state;
      return {
        ...state,
        location: action.location,
        past: [...state.past, state.location],
        future: [],
      };
    case "back": {
      const previous = state.past.at(-1);
      if (!previous) return state;
      return {
        ...state,
        location: previous,
        past: state.past.slice(0, -1),
        future: [state.location, ...state.future],
      };
    }
    case "forward": {
      const next = state.future[0];
      if (!next) return state;
      return {
        ...state,
        location: next,
        past: [...state.past, state.location],
        future: state.future.slice(1),
      };
    }
    case "toggleSidebar":
      return { ...state, sidebarOpen: !state.sidebarOpen };
    default:
      return state;
  }
}

function sameLocation(left: AppLocation, right: AppLocation) {
  if (left.surface !== right.surface) return false;
  if (left.surface === "chat" && right.surface === "chat") {
    return left.threadId === right.threadId;
  }
  if (left.surface === "plugins" && right.surface === "plugins") {
    return left.pluginId === right.pluginId;
  }
  return false;
}
