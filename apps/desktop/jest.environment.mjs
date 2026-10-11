import { TestEnvironment } from "jest-environment-jsdom";

export default class BrowserEnvironment extends TestEnvironment {
  async setup() {
    await super.setup();
    for (const name of [
      "fetch",
      "Request",
      "Response",
      "Headers",
      "ReadableStream",
      "TransformStream",
      "WritableStream",
      "TextEncoder",
      "TextDecoder",
    ]) {
      this.global[name] = globalThis[name];
    }
  }
}
