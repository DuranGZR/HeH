import type { ExpoConfig } from "expo/config";

const iosBundleId = process.env.HEH_IOS_BUNDLE_ID?.trim() || "com.heh.app";
const iosAppGroupId = process.env.HEH_IOS_APP_GROUP?.trim() || "group.com.heh.app";
const iosWidgetBundleId = `${iosBundleId}.widgets`;
const authPublicKey = process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY?.trim();
if (authPublicKey && !/^sb_publishable_[A-Za-z0-9_-]{16,}$/.test(authPublicKey)) {
  throw new Error(
    "EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY must be a public publishable key; never a server secret",
  );
}

const config: ExpoConfig = {
  name: "heh.",
  slug: "heh",
  scheme: "heh",
  version: "0.1.0",
  orientation: "portrait",
  userInterfaceStyle: "automatic",
  ios: {
    supportsTablet: false,
    bundleIdentifier: iosBundleId,
    infoPlist: {
      ITSAppUsesNonExemptEncryption: false,
      NSAppTransportSecurity: {
        NSAllowsLocalNetworking: true,
        NSExceptionDomains: {
          localhost: {
            NSExceptionAllowsInsecureHTTPLoads: true,
          },
        },
      },
    },
  },
  android: {
    package: "com.heh.app",
  },
  plugins: [
    "expo-router",
    "expo-splash-screen",
    "expo-sqlite",
    "expo-secure-store",
    [
      "expo-speech-recognition",
      {
        microphonePermission:
          "heh. sesli ürün araması yapabilmen için mikrofonuna yalnızca sen başlattığında erişir.",
        speechRecognitionPermission:
          "heh. söylediğin ürün kriterlerini Türkçe metne dönüştürmek için konuşma tanımayı kullanır.",
        androidSpeechServicePackages: [
          "com.google.android.googlequicksearchbox",
          "com.google.android.as",
          "com.google.android.tts",
        ],
      },
    ],
    [
      "expo-widgets",
      {
        enableAndroid: false,
        bundleIdentifier: iosWidgetBundleId,
        groupIdentifier: iosAppGroupId,
        widgets: [
          {
            name: "HehQuickSearch",
            displayName: "heh. Hızlı Arama",
            description: "Ana ekrandan sesli veya yazılı ürün aramasını tek dokunuşla başlat.",
            ios: {
              supportedFamilies: ["systemSmall", "systemMedium"],
              initialLayout: "./widgets/HehQuickSearchWidget.tsx",
              contentMarginsDisabled: true,
            },
            android: null,
          },
        ],
      },
    ],
    "./plugins/withHehAndroidWidgets.cjs",
  ],
  extra: {
    eas: {
      projectId: "762d9775-2c9e-482d-9935-34570b63fcba",
    },
  },
};

export default config;
