import {
  useState,
  type FormEvent,
} from "react";

import {
  ArrowUp,
  Square,
} from "lucide-react";

interface Props {
  disabled?: boolean;
  busy: boolean;
  onSend: (message: string) => void;
  onStop: () => void;
}

export default function ChatComposer({
  disabled = false,
  busy,
  onSend,
  onStop,
}: Props) {
  const [message, setMessage] = useState("");

  function submit() {
    const value = message.trim();

    if (!value || disabled || busy) return;

    setMessage("");
    onSend(value);
  }

  function handleSubmit(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    submit();
  }

  return (
    <div>
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-line bg-white p-3 shadow-sm focus-within:border-twiggy-500"
      >
        <textarea
          aria-label="Message Genie"
          value={message}
          onChange={(event) =>
            setMessage(event.target.value)
          }
          placeholder="Tell Genie what you're craving..."
          rows={2}
          maxLength={2000}
          disabled={disabled || busy}
          className="w-full resize-none px-2 py-1 text-sm outline-none placeholder:text-muted"
          onKeyDown={(event) => {
            if (
              event.key === "Enter" &&
              !event.shiftKey &&
              !event.nativeEvent.isComposing
            ) {
              event.preventDefault();
              submit();
            }
          }}
        />

        <div className="flex items-center justify-between gap-3">
          <span className="px-2 text-xs text-muted">
            Enter to send · Shift + Enter for a new line
          </span>

          {busy ? (
            <button
              type="button"
              onClick={onStop}
              aria-label="Stop receiving response"
              title="Stop receiving response"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-ink text-white"
            >
              <Square size={15} fill="currentColor" />
            </button>
          ) : (
            <button
              type="submit"
              aria-label="Send message"
              disabled={disabled || !message.trim()}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-twiggy-600 text-white hover:bg-twiggy-700"
            >
              <ArrowUp size={21} />
            </button>
          )}
        </div>
      </form>

      <p className="mt-2 text-center text-xs text-muted">
        Genie requires your approval before placing an order.
      </p>
    </div>
  );
}