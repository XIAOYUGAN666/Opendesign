import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

class TestResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

Object.assign(globalThis, { ResizeObserver: TestResizeObserver });
Object.assign(HTMLElement.prototype, { scrollTo() {} });

afterEach(() => {
  cleanup();
});
