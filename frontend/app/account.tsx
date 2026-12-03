import { useEffect, useRef, useState } from "react";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import {
  HehApiClient,
  type AccountExport,
  type AccountProfile,
  type DeletionReceipt,
  type HistoryResponse,
} from "@/api";
import { useAccount } from "@/services/account/context";
import { shareHistoryExport } from "@/services/account/export";
import { useLocalStore } from "@/services/storage";
import { useHehTheme } from "@/theme";

export default function AccountScreen() {
  const { user } = useAccount();
  return <AccountContent key={user?.id ?? "guest"} />;
}

function AccountContent() {
  const account = useAccount();
  const local = useLocalStore();
  const router = useRouter();
  const { code: callbackCode } = useLocalSearchParams<{ code?: string }>();
  const { palette } = useHehTheme();
  const [api] = useState(() => new HehApiClient());
  const [available, setAvailable] = useState(false);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [codeSent, setCodeSent] = useState(false);
  const [profile, setProfile] = useState<AccountProfile | null>(null);
  const [cloud, setCloud] = useState<HistoryResponse["items"]>([]);
  const [selection, setSelection] = useState<Set<string>>(new Set());
  const [confirmDelete, setConfirmDelete] = useState("");
  const [clearDevice, setClearDevice] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const callbackHandled = useRef(false);
  const request = account.request;
  const userId = account.user?.id;
  const { completeCallback, ready } = account;

  useEffect(() => {
    let active = true;
    if (account.configured)
      void api
        .getAccountStatus()
        .then((status) => {
          if (active) setAvailable(status.available === true);
        })
        .catch(() => {});
    return () => {
      active = false;
    };
  }, [account.configured, api]);
  useEffect(() => {
    let active = true;
    if (userId)
      void request<AccountProfile>("/api/v1/account")
        .then(async (data) => {
          if (!active) return;
          setProfile(data);
          if (!data.deletion_pending) {
            const history = await request<HistoryResponse>("/api/v1/history");
            if (active) setCloud(history.items);
          }
        })
        .catch(() => {
          if (active)
            setNotice("Hesap verisine ulaşılamadı. Bağlantını kontrol edip sayfayı yeniden aç.");
        });
    return () => {
      active = false;
    };
  }, [userId, request]);
  useEffect(() => {
    if (!available || !ready || !callbackCode || callbackHandled.current) return;
    callbackHandled.current = true;
    router.setParams({ code: undefined });
    if (typeof callbackCode !== "string") return;
    void completeCallback(callbackCode).catch(() => {
      setNotice("Giriş bağlantısı kullanılamadı; e-posta koduyla yeniden dene.");
    });
  }, [completeCallback, ready, available, callbackCode, router]);

  const run = async (operation: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setNotice(null);
    try {
      await operation();
    } catch (error) {
      setNotice(
        error instanceof Error && error.name !== "AbortError"
          ? error.message
          : "İşlem tamamlanamadı. Yeniden dene.",
      );
    } finally {
      setBusy(false);
    }
  };
  const button = (
    label: string,
    action: () => Promise<void> | void,
    id: string,
    disabled = false,
  ) => (
    <Pressable
      testID={id}
      accessibilityRole="button"
      accessibilityState={{ disabled: busy || disabled }}
      disabled={busy || disabled}
      onPress={() => {
        void run(async () => {
          await action();
        });
      }}
      style={[
        styles.button,
        { backgroundColor: palette.ctaBackground, opacity: busy || disabled ? 0.45 : 1 },
      ]}
    >
      <Text style={{ color: palette.ctaText, fontSize: 16 }}>{label}</Text>
    </Pressable>
  );
  const inputStyle = [
    styles.input,
    { color: palette.textPrimary, borderColor: palette.borderControl },
  ];
  return (
    <SafeAreaView style={[styles.screen, { backgroundColor: palette.background }]}>
      <ScrollView
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        automaticallyAdjustKeyboardInsets
      >
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Geri dön"
          onPress={() => {
            if (router.canGoBack()) router.back();
            else router.replace("/more");
          }}
          style={styles.back}
        >
          <Text style={{ color: palette.textPrimary }}>Geri</Text>
        </Pressable>
        <Text accessibilityRole="header" style={[styles.title, { color: palette.textPrimary }]}>
          Veriler ve gizlilik
        </Text>
        <Text style={{ color: palette.textSecondary }}>
          Hesap isteğe bağlıdır. Misafir araması ve cihaz geçmişi giriş yapmadan çalışır.
        </Text>
        {[account.error, local.storageError, notice].filter(Boolean).map((message, i) => (
          <Text key={i} accessibilityLiveRegion="polite" style={{ color: palette.textPrimary }}>
            {message}
          </Text>
        ))}
        {button(
          "Cihaz geçmişini dışa aktar",
          async () => {
            const json = await local.exportHistory();
            if (json) await shareHistoryExport(json);
          },
          "account-export-local",
        )}
        {!account.configured || !available ? (
          <Text style={{ color: palette.textSecondary }}>
            Hesap girişi şu anda kullanılamıyor. Misafir olarak devam edebilirsin.
          </Text>
        ) : null}
        {account.ready && account.configured && available && !account.user ? (
          <>
            <TextInput
              accessibilityLabel="E-posta"
              testID="account-email"
              keyboardType="email-address"
              autoCapitalize="none"
              autoCorrect={false}
              textContentType="emailAddress"
              value={email}
              onChangeText={setEmail}
              maxLength={254}
              style={inputStyle}
            />
            {button(
              codeSent ? "Yeni kod gönder" : "Giriş kodu gönder",
              async () => {
                await account.sendCode(email.trim());
                setCodeSent(true);
                setNotice("Giriş kodu için e-postanı kontrol et.");
              },
              "account-send-code",
            )}
            {codeSent ? (
              <>
                <TextInput
                  accessibilityLabel="Doğrulama kodu"
                  testID="account-code"
                  keyboardType="number-pad"
                  textContentType="oneTimeCode"
                  value={code}
                  onChangeText={setCode}
                  maxLength={10}
                  style={inputStyle}
                />
                {button(
                  "Giriş yap",
                  () => account.verifyCode(email.trim(), code.trim()),
                  "account-verify",
                )}
              </>
            ) : null}
          </>
        ) : null}
        {account.user ? (
          <>
            <Text style={{ color: palette.textPrimary }}>{account.user.email}</Text>
            {button("Çıkış yap", account.signOut, "account-sign-out")}
            {profile ? (
              <>
                {profile.deletion_pending ? (
                  <Text style={{ color: palette.textPrimary }}>
                    Hesap silme işlemi bekliyor. Bulut erişimi kapalı; silmeyi yeniden
                    deneyebilirsin.
                  </Text>
                ) : (
                  <>
                    <Text style={{ color: palette.textSecondary }}>
                      Yalnız seçtiğin kayıtlar ve tema tercihin aktarılır. Bulut geçmişinde son 30
                      gün gösterilir. Bu cihazdaki geçmişi temizlemek bulut geçmişini silmez.
                    </Text>
                    {profile.theme_preference !== local.settings.themeMode
                      ? button(
                          "Hesaptaki tema tercihini uygula",
                          async () => {
                            await local.updateSettings({ themeMode: profile.theme_preference });
                          },
                          "account-apply-theme",
                        )
                      : null}
                    {button(
                      profile.history_sync_enabled
                        ? "Bulut geçmişini kapat ve temizle"
                        : "Bulut geçmişine izin ver",
                      async () => {
                        const updated = await request<AccountProfile>(
                          "/api/v1/account/preferences",
                          "PATCH",
                          {
                            history_sync_enabled: !profile.history_sync_enabled,
                            theme_preference: local.settings.themeMode,
                          },
                        );
                        setProfile(updated);
                        if (!updated.history_sync_enabled) setCloud([]);
                      },
                      "account-consent",
                    )}
                    {profile.history_sync_enabled ? (
                      <>
                        {local.history.map((entry) => (
                          <Pressable
                            key={entry.id}
                            testID={`account-select-${entry.id}`}
                            accessibilityRole="checkbox"
                            accessibilityState={{ checked: selection.has(entry.id) }}
                            accessibilityLabel={entry.summaryText || entry.rawQuery}
                            disabled={busy}
                            onPress={() =>
                              setSelection((old) => {
                                const next = new Set(old);
                                if (next.has(entry.id)) next.delete(entry.id);
                                else next.add(entry.id);
                                return next;
                              })
                            }
                            style={[styles.selection, { borderColor: palette.borderControl }]}
                          >
                            <Text style={{ color: palette.textPrimary }}>
                              {selection.has(entry.id) ? "✓ " : ""}
                              {entry.summaryText || entry.rawQuery}
                            </Text>
                          </Pressable>
                        ))}
                        {button(
                          "Seçilenleri senkronize et",
                          async () => {
                            for (const entry of local.history.filter((item) =>
                              selection.has(item.id),
                            ))
                              await request("/api/v1/history", "POST", {
                                client_id: entry.id,
                                intent: entry.intent,
                                mapping_version: entry.mappingVersion,
                                created_at: new Date(entry.createdAt).toISOString(),
                              });
                            const saved = await request<HistoryResponse>("/api/v1/history");
                            setCloud(saved.items);
                            setSelection(new Set());
                            setNotice("Seçilen kayıtlar senkronize edildi.");
                          },
                          "account-sync",
                          selection.size === 0,
                        )}
                      </>
                    ) : null}
                    <Text
                      accessibilityRole="header"
                      style={{ color: palette.textPrimary, fontSize: 20 }}
                    >
                      Bulut geçmişi
                    </Text>
                    {cloud.length === 0 ? (
                      <Text style={{ color: palette.textSecondary }}>Bulutta kayıt yok.</Text>
                    ) : null}
                    {cloud.map((entry) => (
                      <View
                        key={entry.id}
                        style={[styles.selection, { borderColor: palette.borderControl }]}
                      >
                        <Text style={{ color: palette.textPrimary }}>{entry.intent.raw_query}</Text>
                        {button(
                          "Kaydedilen kriterlerle aç",
                          () => {
                            const key = account.stageReplay(entry);
                            router.push({
                              pathname: "/search",
                              params: { mode: "text", cloudReplay: key },
                            });
                          },
                          `account-open-${entry.id}`,
                        )}
                        {button(
                          "Bulut kaydını sil",
                          async () => {
                            await request(`/api/v1/history/${entry.id}`, "DELETE");
                            setCloud((old) => old.filter((item) => item.id !== entry.id));
                          },
                          `account-delete-${entry.id}`,
                        )}
                      </View>
                    ))}
                    {button(
                      "Bulut geçmişini dışa aktar",
                      async () => {
                        const data = await request<AccountExport>("/api/v1/account/export");
                        await shareHistoryExport(JSON.stringify(data, null, 2));
                      },
                      "account-export-cloud",
                    )}
                  </>
                )}
                <Text
                  accessibilityRole="header"
                  style={{ color: palette.textPrimary, fontSize: 20 }}
                >
                  Hesabı sil
                </Text>
                <Text style={{ color: palette.textSecondary }}>
                  Hesabın ve bulut kayıtların kalıcı olarak silinir. Onaylamak için SİL yaz.
                </Text>
                <TextInput
                  accessibilityLabel="Hesap silme onayı"
                  testID="account-delete-confirm"
                  value={confirmDelete}
                  onChangeText={setConfirmDelete}
                  maxLength={3}
                  style={inputStyle}
                />
                <Pressable
                  accessibilityRole="checkbox"
                  accessibilityState={{ checked: clearDevice }}
                  accessibilityLabel="Bu cihazdaki geçmişi de temizle"
                  onPress={() => setClearDevice(!clearDevice)}
                  style={styles.back}
                >
                  <Text style={{ color: palette.textPrimary }}>
                    {clearDevice ? "✓ " : ""}Bu cihazdaki geçmişi de temizle
                  </Text>
                </Pressable>
                {button(
                  profile.deletion_pending ? "Silme işlemini tekrar dene" : "Hesabımı kalıcı sil",
                  async () => {
                    if (!userId) throw new Error("Oturum değişti.");
                    const result = await request<DeletionReceipt>(
                      "/api/v1/account/deletion",
                      "POST",
                      { confirm: true },
                    );
                    if (result.status === "pending") {
                      setCloud([]);
                      setProfile({
                        ...profile,
                        deletion_pending: true,
                        history_sync_enabled: false,
                      });
                      return;
                    }
                    const cleared = !clearDevice || (await local.clearAllHistory()) !== null;
                    await account.signOut(userId);
                    if (cleared) router.replace("/");
                  },
                  "account-delete",
                  confirmDelete.trim().toLocaleLowerCase("tr-TR") !== "sil",
                )}
              </>
            ) : null}
          </>
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  content: { width: "100%", maxWidth: 560, alignSelf: "center", padding: 24, gap: 16 },
  title: { fontSize: 28, fontWeight: "600" },
  button: {
    minHeight: 48,
    borderRadius: 16,
    padding: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  back: { minHeight: 48, justifyContent: "center" },
  input: { borderWidth: 1, borderRadius: 12, minHeight: 48, padding: 12 },
  selection: { borderWidth: 1, borderRadius: 12, padding: 12, gap: 10 },
});
