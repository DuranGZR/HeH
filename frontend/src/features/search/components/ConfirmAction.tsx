import { Modal, Pressable, Text, View } from "react-native";
import { useHehTheme } from "@/theme";

export function ConfirmAction({
  visible,
  busy,
  title,
  message,
  errorMessage,
  onCancel,
  onConfirm,
}: {
  readonly visible: boolean;
  readonly busy: boolean;
  readonly title: string;
  readonly message: string;
  readonly errorMessage?: string | null;
  readonly onCancel: () => void;
  readonly onConfirm: () => void;
}) {
  const { palette, reducedMotion, typography } = useHehTheme();
  return (
    <Modal
      visible={visible}
      transparent
      animationType={reducedMotion ? "none" : "fade"}
      onRequestClose={() => {
        if (!busy) onCancel();
      }}
    >
      <View
        accessibilityViewIsModal
        style={{
          flex: 1,
          backgroundColor: palette.sheetBackdrop,
          justifyContent: "center",
          alignItems: "center",
          padding: 24,
        }}
      >
        <View
          testID="confirm-action-dialog"
          style={{
            width: "100%",
            maxWidth: 380,
            padding: 24,
            borderRadius: 24,
            gap: 16,
            backgroundColor: palette.surfaceElevated,
          }}
        >
          <Text
            accessibilityRole="header"
            style={[typography.sectionTitle, { color: palette.textPrimary }]}
          >
            {title}
          </Text>
          <Text style={[typography.body, { color: palette.textSecondary }]}>{message}</Text>
          {errorMessage ? (
            <Text
              accessibilityLiveRegion="polite"
              style={[typography.body, { color: palette.textPrimary }]}
            >
              {errorMessage}
            </Text>
          ) : null}
          <View style={{ flexDirection: "row", gap: 12 }}>
            <Pressable
              accessibilityRole="button"
              disabled={busy}
              testID="confirm-action-cancel"
              onPress={onCancel}
              style={{ flex: 1, minHeight: 48, justifyContent: "center", alignItems: "center" }}
            >
              <Text style={[typography.button, { color: palette.textPrimary }]}>Vazgeç</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ disabled: busy, busy }}
              disabled={busy}
              testID="confirm-action-delete"
              onPress={onConfirm}
              style={{
                flex: 1,
                minHeight: 48,
                borderRadius: 16,
                backgroundColor: palette.ctaBackground,
                justifyContent: "center",
                alignItems: "center",
              }}
            >
              <Text style={[typography.button, { color: palette.ctaText }]}>
                {busy ? "Siliniyor…" : "Sil"}
              </Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  );
}
