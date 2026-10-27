module.exports = function (source) {
  const callback = this.async();
  const fileName = this.resourcePath;
  import("typescript").then((module) => {
    const ts = module.default;
    callback(
      null,
      ts.transpileModule(source, {
        compilerOptions: {
          target: ts.ScriptTarget.ES2022,
          module: ts.ModuleKind.ESNext,
          esModuleInterop: true,
          jsx: ts.JsxEmit.ReactJSX,
        },
        fileName,
      }).outputText,
    );
  }, callback);
};
