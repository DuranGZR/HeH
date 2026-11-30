const { AndroidConfig, withAndroidManifest, withDangerousMod } = require("expo/config-plugins");
const fs = require("node:fs/promises");
const path = require("node:path");

const variants = [
  { name: "Small", size: "small" },
  { name: "Medium", size: "medium" },
];

/** CNG-owned files only; repeat prebuilds replace these files and preserve unrelated native code. */
module.exports = function withHehAndroidWidgets(config) {
  const packageName = config.android?.package;
  if (!packageName || !/^[a-zA-Z][\w]*(?:\.[a-zA-Z][\w]*)+$/.test(packageName)) {
    throw new Error("Android widgets require a valid android.package");
  }
  config = withAndroidManifest(config, (mod) => {
    const application = AndroidConfig.Manifest.getMainApplicationOrThrow(mod.modResults);
    const receiverNames = new Set(
      variants.map((v) => `${packageName}.widgets.Heh${v.name}WidgetProvider`),
    );
    application.receiver = [
      ...(application.receiver ?? []).filter(
        (receiver) => !receiverNames.has(receiver.$["android:name"]),
      ),
      ...variants.map((v) => ({
        $: {
          "android:name": `${packageName}.widgets.Heh${v.name}WidgetProvider`,
          "android:exported": "false",
          "android:label": `@string/heh_widget_${v.size}_name`,
        },
        "intent-filter": [
          {
            action: [
              { $: { "android:name": "android.appwidget.action.APPWIDGET_UPDATE" } },
              { $: { "android:name": "android.intent.action.MY_PACKAGE_REPLACED" } },
              { $: { "android:name": "android.intent.action.CONFIGURATION_CHANGED" } },
            ],
          },
        ],
        "meta-data": [
          {
            $: {
              "android:name": "android.appwidget.provider",
              "android:resource": `@xml/heh_widget_${v.name.toLowerCase()}`,
            },
          },
        ],
      })),
    ];
    return mod;
  });
  return withDangerousMod(config, [
    "android",
    async (mod) => {
      // Dangerous mods precede manifest mods, so read the existing main activity directly here.
      const manifestPath = path.join(
        mod.modRequest.platformProjectRoot,
        "app/src/main/AndroidManifest.xml",
      );
      const manifest = await AndroidConfig.Manifest.readAndroidManifestAsync(manifestPath);
      const runnable = AndroidConfig.Manifest.getRunnableActivity(manifest);
      if (!runnable) throw new Error("Android widgets require a launcher activity");
      const activity = runnable.$["android:name"];
      let mainActivity = activity.startsWith(".") ? packageName + activity : activity;
      if (!mainActivity.includes(".")) mainActivity = `${packageName}.${mainActivity}`;
      const main = path.join(mod.modRequest.platformProjectRoot, "app/src/main");
      const javaDir = path.join(main, "java", ...packageName.split("."), "widgets");
      const source = path.join(__dirname, "../widgets/android");
      await fs.mkdir(javaDir, { recursive: true });
      await fs.cp(path.join(source, "res"), path.join(main, "res"), { recursive: true });
      const base = (await fs.readFile(path.join(source, "HehWidgetProvider.java"), "utf8"))
        .replaceAll("__PACKAGE__", packageName)
        .replaceAll("__ACTIVITY__", mainActivity);
      await fs.writeFile(path.join(javaDir, "HehWidgetProvider.java"), base);
      await fs.mkdir(path.join(main, "res/xml"), { recursive: true });
      for (const v of variants) {
        await fs.writeFile(
          path.join(javaDir, `Heh${v.name}WidgetProvider.java`),
          `package ${packageName}.widgets;\nimport ${packageName}.R;\npublic final class Heh${v.name}WidgetProvider extends HehWidgetProvider {\n` +
            `    @Override protected int layout() { return R.layout.heh_widget_${v.size}; }\n}\n`,
        );
        await fs.writeFile(
          path.join(main, `res/xml/heh_widget_${v.name.toLowerCase()}.xml`),
          `<?xml version="1.0" encoding="utf-8"?>\n<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"\n` +
            ` android:minWidth="${v.size === "medium" ? 250 : 110}dp" android:minHeight="${v.size === "medium" ? 110 : 140}dp"\n` +
            ` android:targetCellWidth="${v.size === "medium" ? 4 : 2}" android:targetCellHeight="2"\n` +
            ` android:resizeMode="horizontal|vertical" android:widgetCategory="home_screen" android:updatePeriodMillis="0"\n` +
            ` android:initialLayout="@layout/heh_widget_${v.size}" android:previewLayout="@layout/heh_widget_${v.size}"\n` +
            ` android:description="@string/heh_widget_description" />\n`,
        );
      }
      return mod;
    },
  ]);
};
