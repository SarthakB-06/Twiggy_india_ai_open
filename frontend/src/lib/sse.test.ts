import {
  describe,
  expect,
  it,
} from "vitest";

import { readSSE } from "./sse";

function createStream(chunks: Uint8Array[]) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(chunk);
      }

      controller.close();
    },
  });
}

async function collectEvents(chunks: Uint8Array[]) {
  const events = [];

  for await (
    const event of readSSE(createStream(chunks))
  ) {
    events.push(event);
  }

  return events;
}

describe("SSE parser", () => {
  const encoder = new TextEncoder();

  it("parses multiple events in one chunk", async () => {
    const events = await collectEvents([
      encoder.encode(
        'event: delta\ndata: {"text":"Hello"}\n\n' +
        'event: done\ndata: {"reply":"Hello"}\n\n',
      ),
    ]);

    expect(events).toEqual([
      {
        event: "delta",
        data: { text: "Hello" },
      },
      {
        event: "done",
        data: { reply: "Hello" },
      },
    ]);
  });

  it("handles fragmented JSON", async () => {
    const events = await collectEvents([
      encoder.encode("event: del"),
      encoder.encode('ta\ndata: {"te'),
      encoder.encode('xt":"Hello"}\n'),
      encoder.encode("\n"),
    ]);

    expect(events).toEqual([
      {
        event: "delta",
        data: { text: "Hello" },
      },
    ]);
  });

  it("handles fragmented Unicode characters", async () => {
    const bytes = encoder.encode(
      'event: delta\ndata: {"text":"₹300 में खाना"}\n\n',
    );

    const chunks = Array.from(
      bytes,
      (byte) => Uint8Array.of(byte),
    );

    const events = await collectEvents(chunks);

    expect(events[0].data).toEqual({
      text: "₹300 में खाना",
    });
  });

  it("supports CRLF line endings", async () => {
    const events = await collectEvents([
      encoder.encode(
        'event: status\r\ndata: {"message":"Searching"}\r\n\r\n',
      ),
    ]);

    expect(events[0]).toEqual({
      event: "status",
      data: { message: "Searching" },
    });
  });

  it("ignores keep-alive comments", async () => {
    const events = await collectEvents([
      encoder.encode(
        ': keep-alive\n\n' +
        'event: done\ndata: {"reply":"Complete"}\n\n',
      ),
    ]);

    expect(events).toHaveLength(1);
    expect(events[0].event).toBe("done");
  });

  it("supports multiline event data", async () => {
    const events = await collectEvents([
      encoder.encode(
        'event: delta\ndata: {\ndata: "text":"Hello"\ndata: }\n\n',
      ),
    ]);

    expect(events[0].data).toEqual({
      text: "Hello",
    });
  });

  it("rejects malformed JSON", async () => {
    await expect(
      collectEvents([
        encoder.encode(
          "event: delta\ndata: invalid-json\n\n",
        ),
      ]),
    ).rejects.toThrow(
      "Received an invalid event from Genie.",
    );
  });
});