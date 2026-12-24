import {
    useEffect,
    useRef,
} from "react";

import { Link } from "react-router-dom";

import {
    Sparkles,
    Flame,
    Clock3,
    Wallet,
    Leaf,
    ShieldCheck,
    MapPin,
    LoaderCircle,
    RefreshCw,
    CircleAlert,
    Settings2,
} from "lucide-react";

import { useAuthStore } from "../stores/authStore";
import { useGenieChat } from "../hooks/useGenieChat";

import {
    DIET_OPTIONS,
    profileBudget,
    type UserProfile,
} from "../types/auth";

import ChatMessage from "../components/chat/ChatMessage";
import ChatComposer from "../components/chat/ChatComposer";
import ApprovalCard from "../components/chat/ApprovalCard";

import { useCart } from "../hooks/useCart";

import CartPanel from "../components/cart/CartPanel";
import OrderTracker from "../components/orders/OrderTracker";

const SUGGESTIONS = [
    {
        icon: Flame,
        title: "Something spicy",
        prompt: "Suggest something spicy under ₹300.",
        color: "bg-orange-50 text-orange-600",
    },
    {
        icon: Clock3,
        title: "Quick delivery",
        prompt: "Find food that can arrive within 30 minutes.",
        color: "bg-blue-50 text-blue-600",
    },
    {
        icon: Wallet,
        title: "Budget-friendly",
        prompt: "Find a suitable meal under ₹200.",
        color: "bg-green-50 text-green-700",
    },
    {
        icon: Leaf,
        title: "Surprise me",
        prompt: "Recommend something based on my saved preferences.",
        color: "bg-amber-50 text-amber-700",
    },
];

function PreferencesPanel({
    user,
}: {
    user: UserProfile;
}) {
    const dietLabel =
        DIET_OPTIONS.find(
            (option) => option.value === user.diet,
        )?.label || user.diet;

    return (
        <aside className="hidden w-64 shrink-0 border-r border-line bg-white p-5 xl:block">
            <div className="sticky top-24">
                <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold">
                        Your preferences
                    </h2>

                    <Link
                        to="/profile"
                        aria-label="Edit preferences"
                        className="rounded-lg p-2 text-muted hover:bg-twiggy-50 hover:text-twiggy-600"
                    >
                        <Settings2 size={17} />
                    </Link>
                </div>

                <div className="mt-6 space-y-5">
                    <div className="flex items-start gap-3">
                        <MapPin
                            size={18}
                            className="mt-1 shrink-0 text-twiggy-600"
                        />

                        <div>
                            <p className="text-xs text-muted">
                                Delivering to
                            </p>

                            <p className="mt-1 text-sm font-medium">
                                {user.city}
                            </p>

                            <p className="mt-1 break-words text-xs text-muted">
                                {user.address}
                            </p>
                        </div>
                    </div>

                    <div className="flex items-start gap-3">
                        <Leaf
                            size={18}
                            className="mt-1 shrink-0 text-safety"
                        />

                        <div>
                            <p className="text-xs text-muted">Diet</p>
                            <p className="mt-1 text-sm font-medium">
                                {dietLabel}
                            </p>
                        </div>
                    </div>

                    <div className="flex items-start gap-3">
                        <Wallet
                            size={18}
                            className="mt-1 shrink-0 text-twiggy-600"
                        />

                        <div>
                            <p className="text-xs text-muted">
                                Default budget
                            </p>

                            <p className="mt-1 text-sm font-medium">
                                ₹{profileBudget(user)}
                            </p>
                        </div>
                    </div>

                    <div className="flex items-start gap-3">
                        <ShieldCheck
                            size={18}
                            className="mt-1 shrink-0 text-safety"
                        />

                        <div>
                            <p className="text-xs text-muted">
                                Excluded allergens
                            </p>

                            <div className="mt-2 flex flex-wrap gap-1.5">
                                {user.allergens.length ? (
                                    user.allergens.map((allergen) => (
                                        <span
                                            key={allergen}
                                            className="rounded-full bg-orange-50 px-2.5 py-1 text-xs text-orange-700"
                                        >
                                            {allergen}
                                        </span>
                                    ))
                                ) : (
                                    <span className="text-sm">
                                        None specified
                                    </span>
                                )}
                            </div>
                        </div>
                    </div>
                </div>

                <div className="mt-8 border-t border-line pt-5">
                    <div className="flex items-center gap-2 text-sm font-medium text-safety">
                        <ShieldCheck size={16} />
                        Preferences enforced
                    </div>

                    <p className="mt-2 text-xs leading-relaxed text-muted">
                        Twiggy checks saved dietary restrictions and
                        allergens against its catalogue data.
                    </p>
                </div>
            </div>
        </aside>
    );
}

interface WorkspaceProps {
    token: string;
    user: UserProfile;
}

function ChatWorkspace({
    token,
    user,
}: WorkspaceProps) {
    const chat = useGenieChat(token);

    const commerce = useCart({
        token,
        userId: user.id,
        cartEvent: chat.cartEvent,
        agentBusy: chat.busy,
    });

    const bottomRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({
            behavior: "instant",
            block: "end",
        });
    }, [chat.messages, chat.pending, chat.status]);

    const firstName =
        user.name?.split(" ")[0] || "there";

    const canSend =
        chat.ready &&
        !chat.loadingHistory &&
        !chat.busy &&
        !commerce.updating;

    const currentCart = commerce.cart;

    const isPendingOrder =
        chat.pending?.kind === "order";

    const approvalMatchesCart =
        isPendingOrder &&
        currentCart !== undefined &&
        chat.pending?.cart_revision === currentCart.revision &&
        currentCart.can_checkout &&
        (
            typeof chat.pending?.total !== "number" ||
            Math.round(chat.pending.total * 100) ===
            currentCart.total_paise
        );

    const isPendingBudget =
        chat.pending?.kind === "budget";

    function requestPreview() {
        if (
            !canSend ||
            commerce.fetching ||
            !currentCart?.can_checkout
        ) {
            return;
        }

        void chat.send(
            "Preview my current cart for checkout. " +
            "Do not change its contents.",
        );
    }

    return (
        <div className="flex min-h-[calc(100dvh-72px)] flex-1 flex-col lg:flex-row">
            <PreferencesPanel user={user} />

            <section className="flex min-w-0 flex-1 flex-col">
                <div className="border-b border-line bg-white px-4 py-4 sm:px-8">
                    <div className="mx-auto flex max-w-3xl items-center justify-between gap-3">
                        <div>
                            <h1 className="font-semibold">Genie</h1>

                            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
                                <span className="h-2 w-2 rounded-full bg-green-600" />

                                <span>MCP-powered assistant</span>
                            </div>
                        </div>

                        <div className="flex items-center gap-2">
                            <a
                                href="#live-cart"
                                className="rounded-xl border border-line px-3 py-2 text-xs font-medium lg:hidden"
                            >
                                Cart · {commerce.cart?.item_count ?? 0}
                            </a>

                            <button
                                type="button"
                                aria-label="Reload conversation"
                                title="Reload conversation"
                                disabled={chat.busy || chat.loadingHistory}
                                onClick={() => void chat.reload()}
                                className="rounded-xl border border-line p-2.5 text-muted hover:bg-twiggy-50"
                            >
                                <RefreshCw
                                    size={17}
                                    className={
                                        chat.loadingHistory
                                            ? "animate-spin"
                                            : ""
                                    }
                                />
                            </button>
                        </div>
                    </div>
                </div>

                <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 py-8 sm:px-8">
                    {chat.loadingHistory ? (
                        <div className="flex flex-1 flex-col items-center justify-center gap-3 py-20">
                            <LoaderCircle
                                size={30}
                                className="animate-spin text-twiggy-600"
                            />

                            <p className="text-sm text-muted">
                                Loading your conversation...
                            </p>
                        </div>
                    ) : chat.messages.length === 0 && chat.ready ? (
                        <div className="flex flex-1 flex-col justify-center py-8">
                            <div className="mx-auto flex h-18 w-18 items-center justify-center rounded-3xl bg-twiggy-100 text-twiggy-600">
                                <Sparkles size={32} />
                            </div>

                            <h2 className="mt-6 text-center text-3xl font-bold tracking-tight sm:text-4xl">
                                What's cooking, {firstName}?
                            </h2>

                            <p className="mx-auto mt-3 max-w-md text-center text-sm leading-relaxed text-muted">
                                Tell me what you're craving. I'll help you
                                find food that fits your preferences,
                                budget and delivery needs.
                            </p>

                            <div className="mt-8 grid gap-3 sm:grid-cols-2">
                                {SUGGESTIONS.map((suggestion) => (
                                    <button
                                        key={suggestion.title}
                                        type="button"
                                        disabled={!canSend}
                                        onClick={() =>
                                            void chat.send(suggestion.prompt)
                                        }
                                        className="panel flex items-start gap-3 p-4 text-left hover:border-twiggy-500"
                                    >
                                        <div className={`rounded-xl p-3 ${suggestion.color}`}>
                                            <suggestion.icon size={20} />
                                        </div>

                                        <div>
                                            <p className="text-sm font-semibold">
                                                {suggestion.title}
                                            </p>

                                            <p className="mt-1 text-xs leading-relaxed text-muted">
                                                {suggestion.prompt}
                                            </p>
                                        </div>
                                    </button>
                                ))}
                            </div>
                        </div>
                    ) : (
                        <div className="space-y-7">
                            {chat.messages.map((message, index) => (
                                <ChatMessage
                                    key={message.id}
                                    message={message}
                                    streaming={
                                        chat.busy &&
                                        index === chat.messages.length - 1 &&
                                        message.role === "assistant"
                                    }
                                />
                            ))}
                        </div>
                    )}

                    {chat.busy && (
                        <div
                            role="status"
                            className="mt-5 flex items-center gap-2 text-sm text-muted"
                        >
                            <LoaderCircle
                                size={16}
                                className="animate-spin text-twiggy-600"
                            />

                            {chat.status || "Processing..."}
                        </div>
                    )}

                    {chat.pending && !chat.busy && chat.ready && (
                        <div className="mt-6 sm:ml-12">
                            {isPendingBudget || approvalMatchesCart ? (
                                <ApprovalCard
                                    pending={chat.pending}
                                    cart={
                                        approvalMatchesCart
                                            ? currentCart
                                            : undefined
                                    }
                                    disabled={
                                        !canSend ||
                                        commerce.fetching ||
                                        commerce.loading
                                    }
                                    onConfirm={() => {
                                        if (
                                            canSend &&
                                            !commerce.fetching &&
                                            (isPendingBudget || approvalMatchesCart)
                                        ) {
                                            void chat.send("Yes");
                                        }
                                    }}
                                    onDecline={() =>
                                        void chat.send("No, do not proceed.")
                                    }
                                />
                            ) : isPendingOrder ? (
                                <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
                                    {commerce.fetching || commerce.loading ? (
                                        <p className="text-sm text-amber-800">
                                            Checking the current cart...
                                        </p>
                                    ) : (
                                        <>
                                            <p className="text-sm font-semibold text-amber-900">
                                                Order preview needs to be refreshed
                                            </p>

                                            <p className="mt-2 text-xs text-amber-800">
                                                Your current cart could not be matched
                                                to the earlier confirmation. Generate
                                                a new preview before proceeding.
                                            </p>

                                            <button
                                                type="button"
                                                className="btn-primary mt-3"
                                                disabled={
                                                    !canSend ||
                                                    !currentCart?.can_checkout
                                                }
                                                onClick={requestPreview}
                                            >
                                                Generate new preview
                                            </button>
                                        </>
                                    )}
                                </div>
                            ) : null}
                        </div>
                    )}

                    {chat.lastOrderId && (
                        <div className="mt-6 sm:ml-12">
                            <OrderTracker
                                key={chat.lastOrderId}
                                token={token}
                                userId={user.id}
                                orderId={chat.lastOrderId}
                                disabled={!canSend}
                                onCancel={(orderId) =>
                                    void chat.send(`Cancel order ${orderId}.`)
                                }
                            />
                        </div>
                    )}

                    {chat.error && (
                        <section
                            role="alert"
                            className="mt-5 rounded-xl border border-red-200 bg-red-50 p-4"
                        >
                            <div className="flex items-start gap-2">
                                <CircleAlert
                                    size={18}
                                    className="shrink-0 text-red-600"
                                />

                                <p className="text-sm text-red-700">
                                    {chat.error}
                                </p>
                            </div>

                            <button
                                type="button"
                                className="btn-secondary mt-3"
                                disabled={
                                    chat.busy || chat.loadingHistory
                                }
                                onClick={() => void chat.reload()}
                            >
                                <RefreshCw size={15} />
                                Reload conversation
                            </button>
                        </section>
                    )}

                    <div ref={bottomRef} />
                </div>

                <div className="sticky bottom-0 z-10 border-t border-line bg-canvas/95 px-4 py-4 backdrop-blur-sm sm:px-8">
                    <div className="mx-auto max-w-3xl">
                        <ChatComposer
                            disabled={
                                !chat.ready ||
                                chat.loadingHistory ||
                                commerce.updating
                            }
                            busy={chat.busy}
                            onSend={(message) =>
                                void chat.send(message)
                            }
                            onStop={chat.stop}
                        />
                    </div>
                </div>
            </section>

            <aside
                id="live-cart"
                className="w-full shrink-0 scroll-mt-24 border-t border-line bg-canvas p-4 lg:w-80 lg:border-t-0 lg:border-l"
            >
                <div className="lg:sticky lg:top-24">
                    <CartPanel
                        cart={commerce.cart}
                        loading={commerce.loading}
                        updating={commerce.updating}
                        disabled={
                            !canSend ||
                            commerce.fetching ||
                            isPendingBudget
                        }
                        error={commerce.error}
                        onMutate={(input) =>
                            void commerce.mutate(input)
                        }
                        onPreview={requestPreview}
                        onRefresh={() =>
                            void commerce.refresh()
                        }
                    />
                </div>
            </aside>
        </div>
    );
}

export default function GeniePage() {
    const token = useAuthStore((state) => state.token);
    const user = useAuthStore((state) => state.user);

    if (!token || !user) return null;

    return (
        <ChatWorkspace
            key={token}
            token={token}
            user={user}
        />
    );
}
