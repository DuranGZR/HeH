const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { getConfig } = require("expo/config");

async function verify() {
  const project = path.resolve(__dirname, "..");
  const { exp } = getConfig(project);
  const widgetPlugin = exp.plugins.find(
    (plugin) => Array.isArray(plugin) && plugin[0] === "expo-widgets",
  );
  assert(widgetPlugin, "iOS widget plugin is missing");
  const widgets = widgetPlugin[1].widgets.filter((w) => w.ios !== null);
  assert.equal(widgets.length, 1);
  assert(widgets.every((w) => w.ios.initialLayout));
  const out = path.join(project, "dist/w13");
  await fs.mkdir(out, { recursive: true });
  const configPath = path.join(out, "ios-registry-config.json");
  const registryPath = path.join(out, "ios-layout-registry.json");
  await fs.writeFile(
    configPath,
    JSON.stringify({
      widgets: widgets.map((w) => ({ name: w.name, initialLayout: w.ios.initialLayout })),
    }),
  );
  const packageRoot = path.dirname(require.resolve("expo-widgets/package.json"));
  const result = spawnSync(
    process.execPath,
    [
      path.join(packageRoot, "scripts/build-layout-registry.mjs"),
      project,
      "ios",
      registryPath,
      configPath,
    ],
    { cwd: project, encoding: "utf8", timeout: 120000, windowsHide: true },
  );
  assert.equal(result.status, 0, `${result.error ?? ""}\n${result.stdout}\n${result.stderr}`);
  const registry = JSON.parse(await fs.readFile(registryPath, "utf8"));
  assert.deepEqual(Object.keys(registry.widgets).sort(), widgets.map((w) => w.name).sort());
  assert.deepEqual(registry.widgets.HehQuickSearch.initialProps, {});
  assert(registry.widgets.HehQuickSearch.layout.length > 100, "Compiled isolated layout is empty");
  console.log(
    "PASS: actual expo-widgets iOS layout compiler; configured widget name, isolated layout and first-install props present. Xcode/device NOT_RUN.",
  );
}
verify().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
