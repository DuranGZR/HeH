import { Platform, Share } from "react-native";

/** Explicit export only: OS chooser or a local browser download, never an upload. */
export async function shareHistoryExport(json: string): Promise<void> {
  if (Platform.OS === "web" && typeof document !== "undefined") {
    const url = URL.createObjectURL(new Blob([json], { type: "application/json;charset=utf-8" }));
    try {
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "heh-history.json";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
    } finally {
      URL.revokeObjectURL(url);
    }
    return;
  }
  await Share.share({ title: "heh. Geçmiş dışa aktarımı", message: json });
}
