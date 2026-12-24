import { Sparkles, UserRound } from "lucide-react";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import ToolTrace from "./ToolTrace";

import type {
  ChatMessage as ChatMessageType,
} from "../../types/chat";

interface Props {
  message: ChatMessageType;
  streaming?: boolean;
}

export default function ChatMessage({
  message,
  streaming = false,
}: Props) {
  const isUser = message.role === "user";

  if (isUser) {
    return (
      <div className="flex items-start justify-end gap-3">
        <div className="max-w-[85%] whitespace-pre-wrap wrap-break-word rounded-2xl rounded-tr-sm bg-twiggy-100 px-4 py-3 text-sm leading-relaxed sm:max-w-[75%]">
          {message.content}
        </div>

        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-stone-200 text-ink">
          <UserRound size={17} />
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-3">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-twiggy-600 text-white">
        <Sparkles size={18} />
      </div>

      <div className="min-w-0 flex-1">
        <div className="mb-2 flex items-center gap-2">
          <p className="text-sm font-semibold">Genie</p>

          {streaming && (
            <span className="h-2 w-2 animate-pulse rounded-full bg-twiggy-500" />
          )}
        </div>

        <ToolTrace tools={message.tools} />

        {message.content && (
          <div className="chat-markdown wrap-break-word text-sm leading-relaxed">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              skipHtml
              components={{
                // Prevent externally injected catalogue links
                // and images from becoming active content.
                a: ({ children }) => <span>{children}</span>,
                img: () => null,
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {message.metrics && (
          <div className="mt-3 flex flex-wrap gap-3 text-xs text-muted">
            <span>
              {message.metrics.tool_calls} tool calls
            </span>

            {typeof message.metrics.latency_ms === "number" && (
              <span>
                {(
                  message.metrics.latency_ms / 1000
                ).toFixed(1)}s
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}