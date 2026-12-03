import { HehApiClient, HehApiError, type FetchLike } from "../src/api";
import { MockSearchTransport, toInputIntent } from "../src/features/search/demoFixtures";

describe("HehApiClient (D08 / D10 Contract Parity)", () => {
  it("times out a stalled response body after headers arrive", async () => {
    jest.useFakeTimers();
    try {
      let requestSignal: AbortSignal | null | undefined;
      const client = new HehApiClient({
        timeoutMs: 50,
        fetchImpl: async (_url, init) => {
          requestSignal = init?.signal;
          const response = new Response("{}", { status: 200 });
          jest
            .spyOn(response, "json")
            .mockImplementation(() => new Promise<never>(() => undefined));
          return response;
        },
      });
      const pending = client.parseSearch({ text: "laptop" });
      const assertion = expect(pending).rejects.toMatchObject({ code: "REQUEST_TIMEOUT" });
      await jest.advanceTimersByTimeAsync(51);
      await assertion;
      expect(requestSignal?.aborted).toBe(true);
    } finally {
      jest.useRealTimers();
    }
  });

  it("cancels body consumption when the caller aborts after headers", async () => {
    const controller = new AbortController();
    const client = new HehApiClient({
      fetchImpl: async () => {
        const response = new Response("{}", { status: 200 });
        jest.spyOn(response, "json").mockImplementation(() => new Promise<never>(() => undefined));
        return response;
      },
    });
    const pending = client.parseSearch({ text: "laptop" }, controller.signal);
    await Promise.resolve();
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  });

  it("sends 1-RTT /search/parse and edit-only /search/resolve cleanly", async () => {
    const mockFetch = jest.fn<ReturnType<FetchLike>, Parameters<FetchLike>>().mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          request_id: "req-1",
          parser_version: "1.0.0",
          nlp_mode: "rules",
          confidence_state: "review_required",
          warnings: [],
          intent: {
            schema_version: "2.0.0",
            raw_query: "3000 altı siyah mont",
            normalized_query: "3000 altı siyah mont",
            locale: "tr-TR",
            input_source: "text",
            category_key: "erkek_mont",
            criteria: [],
            logic_groups: [],
          },
          resolution: {
            provider: "trendyol",
            url: "https://www.trendyol.com/sr?wc=118&wg=2&wcl=14&prc=0-3000",
            route_strategy: "canonical_search_query",
            mapping_version: "2026.11.24.1",
            applied_filters: [],
            query_only: [],
            unsupported: [],
            warning_level: "none",
            verification_notice: "notice",
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    const client = new HehApiClient({ baseUrl: "http://127.0.0.1:8000/", fetchImpl: mockFetch });
    const controller = new AbortController();

    const parsed = await client.parseSearch(
      { text: "3000 altı siyah mont", locale: "tr-TR", input_source: "text" },
      controller.signal,
    );

    expect(parsed.request_id).toBe("req-1");
    expect(parsed.onnx_model_version).toBeUndefined();
    expect(parsed.intent.category_key).toBe("erkek_mont");
    const requestOptions = mockFetch.mock.calls[0]?.[1] as { body: string };
    expect(JSON.parse(requestOptions.body).intent_schema_version).toBe("2.2.0");
    expect(mockFetch).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/search/parse",
      expect.objectContaining({
        method: "POST",
        signal: controller.signal,
      }),
    );
  });

  it.each([null, "distil-d49-fp32"])(
    "preserves execution identity %s and criterion provenance through edit-only resolve",
    async (modelVersion) => {
      const fixture = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
      const parsedPayload = {
        ...fixture,
        onnx_model_version: modelVersion,
        intent: {
          ...fixture.intent,
          criteria: (fixture.intent.criteria ?? []).map((criterion) => ({
            ...criterion,
            provenance: "rule" as const,
          })),
        },
      };
      const fetchMock = jest.fn<ReturnType<FetchLike>, Parameters<FetchLike>>();
      fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(parsedPayload)));
      const client = new HehApiClient({ fetchImpl: fetchMock });
      const parsed = await client.parseSearch({ text: "3000 altı erkek mont" });
      expect(parsed.onnx_model_version).toBe(modelVersion);
      expect(parsed.parser_version).toBe(fixture.parser_version);
      expect(parsed.intent).toEqual(parsedPayload.intent);

      const editedIntent = {
        ...parsed.intent,
        criteria: (parsed.intent.criteria ?? []).map((criterion) => ({
          ...criterion,
          provenance: "user_edit" as const,
          source_span: null,
          span_start: null,
          span_end: null,
        })),
      };
      const resolvePayload = {
        request_id: "edit-only",
        intent: editedIntent,
        resolution: parsed.resolution,
        warnings: [],
      };
      fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(resolvePayload)));
      const resolved = await client.resolveSearch({ intent: toInputIntent(editedIntent) });
      expect(resolved.intent).toEqual(editedIntent);
      expect(resolved).not.toHaveProperty("onnx_model_version");
      const requestBody = JSON.parse(String(fetchMock.mock.calls[1]?.[1]?.body));
      expect(requestBody.intent.criteria[0].provenance).toBe("user_edit");
      expect(requestBody).not.toHaveProperty("onnx_model_version");
      expect(requestBody).not.toHaveProperty("parser_version");
      expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual([
        expect.stringContaining("/search/parse"),
        expect.stringContaining("/search/resolve"),
      ]);
    },
  );

  it("maps uniform ApiErrorResponse into typed HehApiError with requestId", async () => {
    const mockFetch = jest.fn<ReturnType<FetchLike>, Parameters<FetchLike>>().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "VALIDATION_ERROR",
            message: "İstek alanlarını kontrol et.",
            request_id: "req-422",
            details: [{ field: "text", reason: "String should have at least 1 character" }],
          },
        }),
        {
          status: 422,
          headers: { "Content-Type": "application/json", "X-Request-ID": "req-422" },
        },
      ),
    );

    const client = new HehApiClient({ fetchImpl: mockFetch });

    await expect(client.parseSearch({ text: "" })).rejects.toMatchObject({
      name: "HehApiError",
      status: 422,
      code: "VALIDATION_ERROR",
      requestId: "req-422",
    } satisfies Partial<HehApiError>);
  });
});
