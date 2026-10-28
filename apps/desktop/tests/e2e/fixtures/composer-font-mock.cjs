// Test-only font responses keep the browser fixture independent of external DNS.
module.exports = new Proxy(
  {},
  {
    get: () =>
      "@font-face { font-family: fixture; src: url(https://example.test/fixture.woff2) format('woff2'); font-style: normal; font-weight: 100 900; }",
  },
);
