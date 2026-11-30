const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");
const { AndroidConfig, compileModsAsync } = require("expo/config-plugins");
const withWidgets = require("../plugins/withHehAndroidWidgets.cjs");

async function verify() {
  assert.throws(() => withWidgets({ android: { package: "../../escape" } }), /android.package/);
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), "heh-widgets-"));
  try {
    const main = path.join(workspace, "android/app/src/main");
    const manifestPath = path.join(main, "AndroidManifest.xml");
    await fs.mkdir(main, { recursive: true });
    await fs.writeFile(
      manifestPath,
      `<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.fixture.heh"><application android:name=".MainApplication">
      <activity android:name=".CustomActivity"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity>
      <receiver android:name=".ExistingReceiver" android:exported="false"/>
    </application></manifest>`,
    );
    const run = () =>
      compileModsAsync(
        withWidgets({ name: "HEH", slug: "heh", android: { package: "com.fixture.heh" } }),
        { projectRoot: workspace, platforms: ["android"], assertMissingModProviders: true },
      );
    await run();
    const first = await fs.readFile(manifestPath, "utf8");
    await run();
    assert.equal(
      await fs.readFile(manifestPath, "utf8"),
      first,
      "Repeated prebuild must be idempotent",
    );
    const manifest = await AndroidConfig.Manifest.readAndroidManifestAsync(manifestPath);
    const receivers = AndroidConfig.Manifest.getMainApplicationOrThrow(manifest).receiver;
    assert.equal(receivers.length, 3);
    assert(receivers.some((r) => r.$["android:name"] === ".ExistingReceiver"));
    for (const receiver of receivers.filter((r) => r.$["android:name"].includes(".widgets."))) {
      assert.equal(receiver.$["android:exported"], "false");
      assert(
        receiver["meta-data"].some((m) => m.$["android:name"] === "android.appwidget.provider"),
      );
    }
    const provider = await fs.readFile(
      path.join(main, "java/com/fixture/heh/widgets/HehWidgetProvider.java"),
      "utf8",
    );
    assert(provider.includes('intent.setClassName(context, "com.fixture.heh.CustomActivity")'));
    assert(!provider.includes("__PACKAGE__") && !provider.includes("__ACTIVITY__"));
    for (const variant of ["small", "medium"]) {
      const xml = await fs.readFile(path.join(main, `res/xml/heh_widget_${variant}.xml`), "utf8");
      assert(xml.includes('android:updatePeriodMillis="0"'));
    }
    console.log(
      "PASS: real Expo mods; two private receivers, custom package/activity, repeatability, unrelated manifest preserved",
    );
  } finally {
    assert(workspace.startsWith(path.join(os.tmpdir(), "heh-widgets-")));
    await fs.rm(workspace, { recursive: true, force: true });
  }
}
verify().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
