import { Pressable, Text, View } from "react-native";
import { useHehTheme } from "@/theme";

export function UndoAction({
  message,
  disabled,
  onRestore,
}: {
  readonly message?: string | null;
  readonly disabled: boolean;
  readonly onRestore: () => void;
}) {
  const { palette, typography } = useHehTheme();
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
      <Text
        testID="criterion-change-message"
        accessibilityLiveRegion="polite"
        style={[typography.caption, { flex: 1, color: palette.textSecondary }]}
      >
        {message ?? "Arama güncellendi."}
      </Text>
      <Pressable
        testID="restore-criterion-button"
        accessibilityRole="button"
        accessibilityLabel="Son değişikliği geri al"
        disabled={disabled}
        onPress={onRestore}
        style={{ minWidth: 64, minHeight: 48, justifyContent: "center", alignItems: "center" }}
      >
        <Text style={[typography.button, { color: palette.textPrimary }]}>Geri al</Text>
      </Pressable>
    </View>
  );
}
