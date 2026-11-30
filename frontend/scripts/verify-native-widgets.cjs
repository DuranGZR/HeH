const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { AndroidConfig } = require("expo/config-plugins");

async function verify() {
  const project = path.resolve(__dirname, "..");
  const sdk = process.env.ANDROID_HOME || process.env.ANDROID_SDK_ROOT;
  assert(sdk, "Set ANDROID_HOME to a real Android SDK; no mock compiler fallback");
  const platforms = (await fs.readdir(path.join(sdk, "platforms")))
    .filter((p) => /^android-\d+$/.test(p))
    .sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  const platform = platforms.at(-1);
  assert(platform, "Android SDK platform is missing");
  const toolDirectories = (await fs.readdir(path.join(sdk, "build-tools"))).sort((a, b) =>
    b.localeCompare(a, undefined, { numeric: true }),
  );
  let aapt;
  for (const directory of toolDirectories) {
    const candidate = path.join(
      sdk,
      "build-tools",
      directory,
      process.platform === "win32" ? "aapt2.exe" : "aapt2",
    );
    try {
      await fs.access(candidate);
      aapt = candidate;
      break;
    } catch {
      /* Try the next installed SDK build tools. */
    }
  }
  assert(aapt, "Real SDK aapt2 is missing");
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), "heh-widgets-"));
  const run = (file, args) => {
    const result = spawnSync(file, args, { encoding: "utf8", timeout: 120000, windowsHide: true });
    assert.equal(
      result.status,
      0,
      `${file}: ${result.error ?? ""}\n${result.stdout}\n${result.stderr}`,
    );
  };
  try {
    const main = path.join(project, "android/app/src/main");
    const manifest = await AndroidConfig.Manifest.readAndroidManifestAsync(
      path.join(main, "AndroidManifest.xml"),
    );
    const receivers = (
      AndroidConfig.Manifest.getMainApplicationOrThrow(manifest).receiver ?? []
    ).filter((r) => /\.widgets\.Heh(?:Small|Medium)WidgetProvider$/.test(r.$["android:name"]));
    assert.equal(receivers.length, 2, "Run expo prebuild --platform android --no-install first");
    const packageName = receivers[0].$["android:name"].split(".widgets.")[0];
    assert(/^[a-zA-Z]\w*(?:\.[a-zA-Z]\w*)+$/.test(packageName));
    assert(receivers.every((r) => r.$["android:exported"] === "false"));
    const res = path.join(workspace, "res");
    await fs.cp(path.join(project, "widgets/android/res"), res, { recursive: true });
    await fs.mkdir(path.join(res, "xml"));
    for (const variant of ["small", "medium"]) {
      await fs.copyFile(
        path.join(main, `res/xml/heh_widget_${variant}.xml`),
        path.join(res, `xml/heh_widget_${variant}.xml`),
      );
    }
    const manifestPath = path.join(workspace, "AndroidManifest.xml");
    await fs.writeFile(
      manifestPath,
      `<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="${packageName}"><application/></manifest>`,
    );
    const androidJar = path.join(sdk, "platforms", platform, "android.jar");
    const compiled = path.join(workspace, "resources.zip");
    const generated = path.join(workspace, "generated");
    run(aapt, ["compile", "--dir", res, "-o", compiled]);
    run(aapt, [
      "link",
      "-o",
      path.join(workspace, "widgets.apk"),
      "--manifest",
      manifestPath,
      "-I",
      androidJar,
      "--java",
      generated,
      "--min-sdk-version",
      "28",
      "--target-sdk-version",
      platform.split("-")[1],
      compiled,
    ]);
    const javaDirectory = path.join(main, "java", ...packageName.split("."), "widgets");
    const javaFiles = (await fs.readdir(javaDirectory))
      .filter((f) => f.endsWith(".java"))
      .map((f) => path.join(javaDirectory, f));
    assert.equal(javaFiles.length, 3);
    run(
      process.env.JAVA_HOME
        ? path.join(
            process.env.JAVA_HOME,
            "bin",
            process.platform === "win32" ? "javac.exe" : "javac",
          )
        : "javac",
      [
        "--release",
        "8",
        "-cp",
        androidJar,
        "-d",
        path.join(workspace, "classes"),
        ...javaFiles,
        path.join(generated, ...packageName.split("."), "R.java"),
      ],
    );
    const report = {
      as_of: new Date().toISOString(),
      android_platform: platform,
      resource_compile_link: "PASS",
      native_provider_compile: "PASS",
      receivers: 2,
      full_application_apk: "NOT_RUN",
      ios_xcode_build: "VERIFY_REQUIRED",
      physical_device_acceptance: "VERIFY_REQUIRED",
    };
    await fs.mkdir(path.join(project, "dist/w13"), { recursive: true });
    await fs.writeFile(
      path.join(project, "dist/w13/native-widget-verification.json"),
      JSON.stringify(report, null, 2) + "\n",
    );
    console.log(JSON.stringify(report));
  } finally {
    assert(workspace.startsWith(path.join(os.tmpdir(), "heh-widgets-")));
    await fs.rm(workspace, { recursive: true, force: true });
  }
}
verify().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
