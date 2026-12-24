import {
    useCallback,
    useEffect,
    useRef,
    useState,
} from "react";

import { chatApi } from "../lib/chatApi";
import { ApiError } from "../lib/api";
import { useAuthStore } from "../stores/authStore";

import type {
    ChatMessage,
    ChatHistory,
    DoneEvent,
    PendingApproval,
    ToolCall,
} from "../types/chat";

function makeId(): string {
    return crypto.randomUUID();
}

function historyToMessages(
    history: ChatHistory,
): ChatMessage[] {
    return history.messages.map((message, index) => ({
        id: `history-${index}`,
        role: message.role,
        content: message.content,
        tools: [],
    }));
}

export function useGenieChat(token: string) {
    const [messages, setMessages] =
        useState<ChatMessage[]>([]);

    const [pending, setPending] =
        useState<PendingApproval | null>(null);

    const [lastOrderId, setLastOrderId] =
        useState<string | null>(null);

    const [loadingHistory, setLoadingHistory] =
        useState(true);

    const [ready, setReady] = useState(false);
    const [busy, setBusy] = useState(false);
    const [status, setStatus] = useState("");
    const [error, setError] = useState("");

    // These will feed our commerce panels in F3.
    const [cartEvent, setCartEvent] =
        useState<unknown>(null);

    const [previewEvent, setPreviewEvent] =
        useState<unknown>(null);

    const [orderEvent, setOrderEvent] =
        useState<unknown>(null);

    const historyController =
        useRef<AbortController | null>(null);

    const streamController =
        useRef<AbortController | null>(null);

    const busyRef = useRef(false);

    const logout = useAuthStore((state) => state.logout);

    const fetchHistory = useCallback(
        (controller: AbortController) => {
            return chatApi
                .history(token, controller.signal)
                .then((history) => {
                    if (controller.signal.aborted) return;

                    setMessages(historyToMessages(history));
                    setPending(history.pending ?? null);
                    setLastOrderId(history.last_order_id ?? null);
                    setReady(true);
                })
                .catch((err: unknown) => {
                    if (controller.signal.aborted) return;

                    if (
                        err instanceof ApiError &&
                        err.status === 401
                    ) {
                        logout();
                        return;
                    }

                    setError(
                        err instanceof Error
                            ? err.message
                            : "Unable to load conversation history.",
                    );
                })
                .finally(() => {
                    if (!controller.signal.aborted) {
                        setLoadingHistory(false);
                    }
                });
        },
        [token, logout],
    );

    // Triggered manually by the user.
    const loadHistory = useCallback(() => {
        if (busyRef.current) return;

        historyController.current?.abort();

        const controller = new AbortController();
        historyController.current = controller;

        setLoadingHistory(true);
        setReady(false);
        setError("");

        return fetchHistory(controller);
    }, [fetchHistory]);

    // Initial conversation loading.
    useEffect(() => {
        const controller = new AbortController();

        historyController.current = controller;

        void fetchHistory(controller);

        return () => {
            controller.abort();
            historyController.current?.abort();
            streamController.current?.abort();
        };
    }, [fetchHistory]);


    async function send(input: string) {
        const message = input.trim();

        if (
            !message ||
            !ready ||
            loadingHistory ||
            busyRef.current
        ) {
            return;
        }

        busyRef.current = true;

        const userId = makeId();
        const assistantId = makeId();
        const controller = new AbortController();

        streamController.current = controller;

        setBusy(true);
        setError("");
        setPending(null);
        setPreviewEvent(null);
        setStatus("Genie is thinking...");

        setMessages((previous) => [
            ...previous,
            {
                id: userId,
                role: "user",
                content: message,
                tools: [],
            },
            {
                id: assistantId,
                role: "assistant",
                content: "",
                tools: [],
            },
        ]);

        function updateAssistant(
            updater: (message: ChatMessage) => ChatMessage,
        ) {
            setMessages((previous) =>
                previous.map((item) =>
                    item.id === assistantId
                        ? updater(item)
                        : item,
                ),
            );
        }

        try {
            for await (const { event, data } of chatApi.stream(
                token,
                message,
                controller.signal,
            )) {
                if (controller.signal.aborted) break;

                switch (event) {
                    case "status":
                        setStatus(
                            String(data.message || "Processing..."),
                        );
                        break;

                    case "tool_start": {
                        const tool: ToolCall = {
                            id: makeId(),
                            name: String(data.name || "unknown_tool"),
                            arguments: data.arguments as
                                | Record<string, unknown>
                                | undefined,
                            status: "running",
                        };

                        setStatus("Using Twiggy's MCP tools...");

                        updateAssistant((current) => ({
                            ...current,
                            tools: [...current.tools, tool],
                        }));

                        break;
                    }

                    case "tool_result": {
                        const name = String(data.name);
                        const success = data.success === true;

                        updateAssistant((current) => {
                            const tools = [...current.tools];

                            let index = -1;

                            for (let i = tools.length - 1; i >= 0; i--) {
                                if (
                                    tools[i].name === name &&
                                    tools[i].status === "running"
                                ) {
                                    index = i;
                                    break;
                                }
                            }

                            const result: ToolCall = {
                                id: index >= 0
                                    ? tools[index].id
                                    : makeId(),

                                name,

                                arguments:
                                    index >= 0
                                        ? tools[index].arguments
                                        : undefined,

                                status: success ? "success" : "error",
                                result: data.result,
                            };

                            if (index >= 0) {
                                tools[index] = result;
                            } else {
                                tools.push(result);
                            }

                            return {
                                ...current,
                                tools,
                            };
                        });

                        break;
                    }

                    case "delta":
                        setStatus("Genie is responding...");

                        if (typeof data.text === "string") {
                            const text = data.text;

                            updateAssistant((current) => ({
                                ...current,
                                content: current.content + text,
                            }));
                        }

                        break;

                    case "cart":
                        setCartEvent(data);
                        break;

                    case "preview":
                        setPreviewEvent(data);
                        break;

                    case "order":
                        setOrderEvent(data);
                        break;

                    case "budget_approval":
                        setStatus("Waiting for budget approval...");
                        break;

                    case "done": {
                        const done = data as unknown as DoneEvent;

                        if (typeof done.reply !== "string") {
                            throw new Error(
                                "Genie returned an invalid final response.",
                            );
                        }

                        // The final reply is authoritative.
                        // Do not append it to streamed deltas.
                        updateAssistant((current) => ({
                            ...current,
                            content: done.reply,
                            metrics: done.metrics,
                        }));

                        setLastOrderId(done.last_order_id ?? null);
                        break;
                    }

                    default:
                        break;
                }
            }

            if (controller.signal.aborted) {
                throw new Error("Connection interrupted.");
            }

            // Reconcile with persisted server state.
            // Approval controls depend on the server's response.
            const history = await chatApi.history(
                token,
                controller.signal,
            );

            if (controller.signal.aborted) {
                throw new Error("Connection interrupted.");
            }

            setPending(history.pending ?? null);
            setLastOrderId(history.last_order_id ?? null);
            setReady(true);
        } catch (err) {
            if (err instanceof ApiError && err.status === 401) {
                logout();
                return;
            }

            setReady(false);
            setPending(null);

            updateAssistant((current) => ({
                ...current,
                tools: current.tools.map((tool) =>
                    tool.status === "running"
                        ? { ...tool, status: "interrupted" }
                        : tool,
                ),

                content:
                    current.content ||
                    "This response could not be completed.",
            }));

            setError(
                `${controller.signal.aborted
                    ? "Stopped receiving the response."
                    : err instanceof Error
                        ? err.message
                        : "Something went wrong."} Reload conversation to check the latest server state before continuing.`,
            );
        } finally {
            busyRef.current = false;
            setBusy(false);
            setStatus("");

            if (streamController.current === controller) {
                streamController.current = null;
            }
        }
    }

    function stop() {
        streamController.current?.abort();
    }

    return {
        messages,
        pending,
        lastOrderId,

        cartEvent,
        previewEvent,
        orderEvent,

        loadingHistory,
        ready,
        busy,
        status,
        error,

        send,
        stop,
        reload: loadHistory,
    };
}