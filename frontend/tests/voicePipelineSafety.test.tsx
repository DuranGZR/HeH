import { act, fireEvent, render, screen } from "@testing-library/react-native";

import { VoiceEntry } from "../src/features/search/components/VoiceEntry";
import { SpeechSessionController } from "../src/services/speech/stateMachine";
import type { SpeechProvider, SpeechProviderCallbacks } from "../src/services/speech/types";
import { HehThemeProvider } from "../src/theme";

function createProvider() {
  let callbacks: SpeechProviderCallbacks;
  const cleanup = jest.fn();
  const abort = jest.fn();
  const provider: SpeechProvider = {
    isAvailable: () => true,
    supportsOnDevice: () => false,
    getPermission: async () => ({ status: "granted", canAskAgain: true }),
    requestPermission: async () => ({ status: "granted", canAskAgain: true }),
    startListening: (_locale, next) => {
      callbacks = next;
      return cleanup;
    },
    stopListening: jest.fn(),
    abortListening: abort,
  };
  return { provider, getCallbacks: () => callbacks, cleanup, abort };
}

describe("voice pipeline safety", () => {
  afterEach(() => jest.useRealTimers());

  it("allows complex requests beyond 15 seconds with a bounded 45-second session", async () => {
    jest.useFakeTimers();
    const fake = createProvider();
    const controller = new SpeechSessionController(fake.provider);
    await controller.start();
    fake.getCallbacks().onStart();
    fake.getCallbacks().onPartialResult("samsung veya dell monitör");
    jest.advanceTimersByTime(30_000);
    expect(controller.getState().status).toBe("listening");
    jest.advanceTimersByTime(15_000);
    expect(controller.getState().requiresConfirmation).toBe(true);
    expect(fake.abort).toHaveBeenCalledTimes(1);
  });

  it("keeps completed text immutable when queued native events arrive after cleanup", async () => {
    const fake = createProvider();
    const controller = new SpeechSessionController(fake.provider);
    await controller.start();
    const callbacks = fake.getCallbacks();
    callbacks.onFinalResult("beyaz olmayan monitör");
    const completed = controller.getState();
    callbacks.onFinalResult("beyaz monitör");
    callbacks.onError("NETWORK_ERROR", "late error");
    callbacks.onEmptyResult();
    callbacks.onPartialResult("late partial");
    callbacks.onEnd();
    expect(controller.getState()).toBe(completed);
    expect(completed.requiresConfirmation).toBe(false);
    expect(fake.cleanup).toHaveBeenCalledTimes(1);
  });

  it.each(["end", "timeout", "stop-grace"])(
    "preserves partial text for review on %s and rejects late final text",
    async (finish) => {
      jest.useFakeTimers();
      const fake = createProvider();
      const controller = new SpeechSessionController(fake.provider, "tr-TR", 100, 20);
      await controller.start();
      const callbacks = fake.getCallbacks();
      callbacks.onStart();
      callbacks.onPartialResult("samsung veya dell beyaz");
      // A native abort can synchronously emit a queued final result.
      fake.abort.mockImplementation(() => callbacks.onFinalResult("wrong final"));
      if (finish === "end") callbacks.onEnd();
      else if (finish === "timeout") jest.advanceTimersByTime(100);
      else {
        controller.stop();
        jest.advanceTimersByTime(20);
      }
      expect(controller.getState()).toMatchObject({
        status: "transcribed",
        finalTranscript: "samsung veya dell beyaz",
        requiresConfirmation: true,
      });
      callbacks.onFinalResult("another late result");
      expect(controller.getState().finalTranscript).toBe("samsung veya dell beyaz");
      expect(fake.cleanup).toHaveBeenCalledTimes(1);
    },
  );

  it("unlocks when the OS ends before announcing microphone startup", async () => {
    const fake = createProvider();
    const controller = new SpeechSessionController(fake.provider);
    await controller.start();
    fake.getCallbacks().onEnd();
    expect(controller.getState()).toMatchObject({ status: "error", errorCode: "EMPTY_TRANSCRIPT" });
    await controller.start();
    expect(controller.getState().status).toBe("starting");
    controller.dispose();
  });

  it("does not throw or accept late text when native abort fails on background", async () => {
    const fake = createProvider();
    const controller = new SpeechSessionController(fake.provider);
    await controller.start();
    fake.abort.mockImplementation(() => {
      throw new Error("native abort failure");
    });
    expect(() => controller.handleAppBackground()).not.toThrow();
    fake.getCallbacks().onFinalResult("late text");
    expect(controller.getState().status).toBe("cancelled");
  });

  it.each(["start", "stop"])(
    "aborts and rejects late events after native %s throws",
    async (failure) => {
      const fake = createProvider();
      if (failure === "start") {
        const start = fake.provider.startListening;
        fake.provider.startListening = (locale, callbacks) => {
          start(locale, callbacks);
          throw new Error("native startup failed");
        };
      } else {
        fake.provider.stopListening = () => {
          throw new Error("native stop failed");
        };
      }
      const controller = new SpeechSessionController(fake.provider);
      await controller.start();
      if (failure === "stop") controller.stop();
      fake.getCallbacks().onFinalResult("late final");
      expect(controller.getState()).toMatchObject({ status: "error", errorCode: "PLATFORM_ERROR" });
      expect(fake.abort).toHaveBeenCalledTimes(1);
    },
  );

  it("requires explicit review of partial text before sending it to NLP", async () => {
    const fake = createProvider();
    const onTranscriptReady = jest.fn();
    await render(
      <HehThemeProvider initialMode="light" initialReduceMotion>
        <VoiceEntry
          speechProvider={fake.provider}
          onTranscriptReady={onTranscriptReady}
          onSwitchToText={jest.fn()}
        />
      </HehThemeProvider>,
    );
    await fireEvent.press(screen.getByTestId("voice-mic-toggle"));
    await act(async () => {
      fake.getCallbacks().onStart();
      fake.getCallbacks().onPartialResult("beyaz monitör");
      fake.getCallbacks().onEnd();
    });
    expect(onTranscriptReady).not.toHaveBeenCalled();
    expect(screen.getByTestId("voice-transcript-confirmation")).toBeTruthy();
    await fireEvent.changeText(
      screen.getByTestId("voice-transcript-input"),
      "beyaz olmayan monitör",
    );
    await fireEvent.press(screen.getByTestId("voice-transcript-submit"));
    expect(onTranscriptReady).toHaveBeenCalledTimes(1);
    expect(onTranscriptReady).toHaveBeenCalledWith("beyaz olmayan monitör");
  });

  it("allows explicitly accepting an unchanged partial transcript", async () => {
    const fake = createProvider();
    const onTranscriptReady = jest.fn();
    await render(
      <HehThemeProvider initialMode="dark" initialReduceMotion>
        <VoiceEntry
          speechProvider={fake.provider}
          onTranscriptReady={onTranscriptReady}
          onSwitchToText={jest.fn()}
        />
      </HehThemeProvider>,
    );
    await fireEvent.press(screen.getByTestId("voice-mic-toggle"));
    await act(async () => {
      fake.getCallbacks().onStart();
      fake.getCallbacks().onPartialResult("samsung monitör");
      fake.getCallbacks().onEnd();
    });
    await fireEvent.press(screen.getByTestId("voice-transcript-submit"));
    expect(onTranscriptReady).toHaveBeenCalledWith("samsung monitör");
  });
});
