import type { ServerEvent } from "../types/chat";

export async function* readSSE(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<ServerEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8");

  let buffer = "";
  let eventName = "message";
  let dataLines: string[] = [];

  try {
    while (true) {
      const { done, value } = await reader.read();

      if (done) {
        buffer += decoder.decode();
      } else {
        buffer += decoder.decode(value, {
          stream: true,
        });
      }

      let newlineIndex: number;

      while (
        (newlineIndex = buffer.indexOf("\n")) !== -1
      ) {
        let line = buffer.slice(0, newlineIndex);

        buffer = buffer.slice(newlineIndex + 1);

        // Support LF and CRLF line endings.
        if (line.endsWith("\r")) {
          line = line.slice(0, -1);
        }

        // Empty line marks the end of an SSE event.
        if (line === "") {
          if (dataLines.length > 0) {
            const rawData = dataLines.join("\n");

            let data: unknown;

            try {
              data = JSON.parse(rawData);
            } catch {
              throw new Error(
                "Received an invalid event from Genie.",
              );
            }

            if (
              !data ||
              typeof data !== "object" ||
              Array.isArray(data)
            ) {
              throw new Error(
                "Genie returned an invalid event payload.",
              );
            }

            yield {
              event: eventName,
              data: data as Record<string, unknown>,
            };
          }

          eventName = "message";
          dataLines = [];
          continue;
        }

        // Ignore SSE comments and keep-alive messages.
        if (line.startsWith(":")) continue;

        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          let data = line.slice(5);

          if (data.startsWith(" ")) {
            data = data.slice(1);
          }

          dataLines.push(data);
        }
      }

      if (done) break;
    }
  } finally {
    try {
      await reader.cancel();
    } catch {
      // The connection may already be closed.
    }

    reader.releaseLock();
  }
}