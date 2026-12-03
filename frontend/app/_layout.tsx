import { QueryClientProvider } from "@tanstack/react-query";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { getSharedQueryClient } from "@/api";
import { LocalStoreProvider } from "@/services/storage";
import { AccountProvider } from "@/services/account/AccountProvider";
import { HehThemeProvider, useHehTheme } from "@/theme";

function ThemedRootStack() {
  const { isDark, palette, motion } = useHehTheme();

  return (
    <>
      <StatusBar style={isDark ? "light" : "dark"} />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: palette.background },
          animation: motion.reducedMotion ? "none" : "slide_from_right",
          animationDuration: motion.pageMs,
        }}
      >
        <Stack.Screen
          name="search"
          options={{
            animation: motion.reducedMotion ? "none" : "fade",
            animationDuration: motion.normalMs,
          }}
        />
        <Stack.Screen
          name="more/index"
          options={{
            presentation: "transparentModal",
            animation: "none",
            contentStyle: { backgroundColor: "transparent" },
          }}
        />
      </Stack>
    </>
  );
}

/** Root navigation layout wrapped in query cache, theme, contrast, and safe-area providers. */
export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <QueryClientProvider client={getSharedQueryClient()}>
        <HehThemeProvider>
          <LocalStoreProvider>
            <AccountProvider>
              <ThemedRootStack />
            </AccountProvider>
          </LocalStoreProvider>
        </HehThemeProvider>
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}
