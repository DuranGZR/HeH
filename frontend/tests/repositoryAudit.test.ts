import { Platform } from "react-native";

import { HehApiClient } from "../src/api";
import { launchSafeProviderRedirect } from "../src/features/search/externalRedirect";
import {
  parseTurkishPriceDraft,
  updatePriceCriterionInIntent,
} from "../src/features/search/criteriaAst";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import { resolveDefaultSearchTransport } from "../src/features/search/queryHooks";
import { resolveDefaultSpeechProvider } from "../src/services/speech/mockSpeechProvider";
import { isHistoryIntent } from "../src/services/storage/historySnapshot";
import { WebLocalRepository } from "../src/services/storage/webStorageRepository";

describe("repository audit regressions", () => {
  it("does not turn an unchanged exclusive/preferred price into an inclusive mandatory filter", async () => {
    const base = (await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" }))
      .intent;
    const intent = {
      ...base,
      criteria: (base.criteria ?? []).map((node) =>
        node.field === "price"
          ? {
              ...node,
              operator: "lte" as const,
              required: false,
              modality: "should" as const,
              value: {
                min_amount: "0",
                max_amount: "3000",
                min_inclusive: true,
                max_inclusive: false,
                currency: "TRY" as const,
              },
            }
          : node,
      ),
    };
    const price = intent.criteria.find((node) => node.field === "price");
    if (!price) throw new Error("Fixture requires a price criterion");
    expect(updatePriceCriterionInIntent(intent, price.id, null, "3000.00")).toBe(intent);
    expect(parseTurkishPriceDraft("1..000,50")).toBeNull();
    expect(parseTurkishPriceDraft("12.34,56")).toBeNull();
    expect(parseTurkishPriceDraft("1.000,50")).toBe("1000.50");
  });
  it.each([
    "https://",
    "https://api.example.com?token=x",
    "https://u:p@api.example.com",
    "https://api.example.com/#fragment",
    "ftp://api.example.com",
  ])("rejects invalid API base configuration %s", (baseUrl) => {
    expect(() => new HehApiClient({ baseUrl })).toThrow(/URL/);
  });

  it("requires explicit HTTPS and refuses mock search/speech in release builds", () => {
    const descriptor = Object.getOwnPropertyDescriptor(globalThis, "__DEV__");
    Object.defineProperty(globalThis, "__DEV__", { configurable: true, value: false });
    try {
      expect(() => new HehApiClient({ baseUrl: "" })).toThrow(/required/);
      expect(() => new HehApiClient({ baseUrl: "http://api.example.com" })).toThrow(/HTTPS/);
      expect(() => new HehApiClient({ baseUrl: "https://api.example.com" })).not.toThrow();
      expect(() => resolveDefaultSearchTransport({ useMock: true })).toThrow(/development/);
      expect(() => resolveDefaultSpeechProvider({ useMock: true })).toThrow(/development/);
    } finally {
      if (descriptor) Object.defineProperty(globalThis, "__DEV__", descriptor);
      else Reflect.deleteProperty(globalThis, "__DEV__");
    }
  });

  it("does not treat noopener null as failure or open a second browser tab", async () => {
    const os = Object.getOwnPropertyDescriptor(Platform, "OS");
    const windowDescriptor = Object.getOwnPropertyDescriptor(globalThis, "window");
    const open = jest.fn(() => null);
    Object.defineProperty(Platform, "OS", { configurable: true, value: "web" });
    Object.defineProperty(globalThis, "window", { configurable: true, value: { open } });
    try {
      const promise = launchSafeProviderRedirect("https://www.trendyol.com/sr?q=mont");
      expect(open).toHaveBeenCalledTimes(1);
      expect(await promise).toMatchObject({ opened: true, target: "primary" });
      expect(open).toHaveBeenCalledWith(
        "https://www.trendyol.com/sr?q=mont",
        "_blank",
        "noopener,noreferrer",
      );
    } finally {
      if (os) Object.defineProperty(Platform, "OS", os);
      if (windowDescriptor) Object.defineProperty(globalThis, "window", windowDescriptor);
      else Reflect.deleteProperty(globalThis, "window");
    }
  });

  it("filters malformed stored intent shapes before replay", async () => {
    expect(isHistoryIntent({ raw_query: "x", normalized_query: "x", criteria: [null] })).toBe(
      false,
    );
    const descriptor = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
    Object.defineProperty(globalThis, "localStorage", {
      configurable: true,
      value: {
        getItem: () =>
          JSON.stringify({
            history: [
              {
                id: "bad",
                rawQuery: "x",
                mappingVersion: "v1",
                createdAt: Date.now(),
                intent: "broken",
              },
            ],
          }),
      },
    });
    try {
      expect(await new WebLocalRepository().listHistory()).toEqual([]);
    } finally {
      if (descriptor) Object.defineProperty(globalThis, "localStorage", descriptor);
      else Reflect.deleteProperty(globalThis, "localStorage");
    }
  });
});
