import { cleanup } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import React from "react";
import { afterEach, vi } from "vitest";

vi.mock("react-resizable-panels", async () => {
  const actual = (await vi.importActual("react-resizable-panels")) as any;
  return {
    ...actual,
    Group: ({ children, className }: any) =>
      React.createElement("div", { className }, children),
    Panel: React.forwardRef(({ children, className }: any, ref: any) =>
      React.createElement("div", { ref, className }, children),
    ),
    Separator: ({ className }: any) =>
      React.createElement("div", { className }),
  };
});

afterEach(() => {
  cleanup();
});

class TestResizeObserver implements ResizeObserver {
  private callback: ResizeObserverCallback;

  constructor(callback: ResizeObserverCallback) {
    this.callback = callback;
  }

  disconnect() {}

  observe(target: Element) {
    Promise.resolve().then(() => {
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
              toJSON: () => {},
            },
            borderBoxSize: [],
            contentBoxSize: [],
            devicePixelContentBoxSize: [],
          },
        ],
        this,
      );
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
