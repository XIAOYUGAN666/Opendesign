import "@testing-library/jest-dom";
import { cleanup } from "@testing-library/react";
import React, { act } from "react";
import type {
  GroupProps,
  PanelProps,
  SeparatorProps,
} from "react-resizable-panels";

jest.mock("react-resizable-panels", () => {
  const actual = jest.requireActual<typeof import("react-resizable-panels")>(
    "react-resizable-panels",
  );

  return {
    ...actual,
    Group: ({ children, className, ...props }: GroupProps) =>
      React.createElement(
        "div",
        { ...(props as React.HTMLAttributes<HTMLDivElement>), className },
        children,
      ),
    Panel: React.forwardRef<HTMLDivElement, PanelProps>(function MockPanel(
      { children, className, defaultSize, minSize, maxSize, ...props },
      ref,
    ) {
      return React.createElement(
        "div",
        {
          ...(props as React.HTMLAttributes<HTMLDivElement>),
          "data-default-size": defaultSize,
          "data-min-size": minSize,
          "data-max-size": maxSize,
          ref,
          className,
        },
        children,
      );
    }),
    Separator: ({ children, className, ...props }: SeparatorProps) =>
      React.createElement(
        "div",
        {
          ...(props as React.HTMLAttributes<HTMLDivElement>),
          "aria-label": props["aria-label"],
          className,
          role: "separator",
        },
        children,
      ),
  };
});

afterEach(() => {
  cleanup();
});

class TestResizeObserver implements ResizeObserver {
  private readonly callback: ResizeObserverCallback;

  constructor(callback: ResizeObserverCallback) {
    this.callback = callback;
  }

  disconnect() {}

  observe(target: Element) {
    Promise.resolve().then(() => {
      act(() => {
        this.callback(
          [
            {
              target,
              contentRect: {
                width: 1200,
                height: 800,
                top: 0,
                left: 0,
                bottom: 800,
                right: 1200,
                x: 0,
                y: 0,
                toJSON: () => ({}),
              },
              borderBoxSize: [],
              contentBoxSize: [],
              devicePixelContentBoxSize: [],
            },
          ],
          this,
        );
      });
    });
  }

  unobserve() {}
}

Object.defineProperty(globalThis, "ResizeObserver", {
  configurable: true,
  value: TestResizeObserver,
});

Object.defineProperties(HTMLElement.prototype, {
  getAnimations: {
    configurable: true,
    value: () => [],
  },
  scrollTo: {
    configurable: true,
    value: () => {},
  },
  scrollIntoView: {
    configurable: true,
    value: () => {},
  },
  offsetWidth: {
    configurable: true,
    get() {
      return 1200;
    },
  },
  offsetHeight: {
    configurable: true,
    get() {
      return 800;
    },
  },
});
