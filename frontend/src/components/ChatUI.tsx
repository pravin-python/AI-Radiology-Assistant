"use client";

import React, { useState, useRef, useEffect, useCallback } from "react";
import MessageBubble from "@/components/MessageBubble";
import { sendChatMessage, type Citation, type Source } from "@/lib/api";

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    citations?: Citation[];
    sources?: Source[];
    isStreaming?: boolean;
}

const SUGGESTIONS = [
    "What are the key differences between CT and MRI for brain imaging?",
    "Explain the BI-RADS classification system in mammography.",
    "What is the role of PET-CT in oncology staging?",
    "Describe common chest X-ray findings in pneumonia.",
];

export default function ChatUI() {
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState("");
    const [isLoading, setIsLoading] = useState(false);
    const [conversationId] = useState(() => crypto.randomUUID());
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);

    const scrollToBottom = useCallback(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, []);

    useEffect(() => {
        scrollToBottom();
    }, [messages, scrollToBottom]);

    const handleSend = async (text?: string) => {
        const query = text || input.trim();
        if (!query || isLoading) return;

        setInput("");
        const userMsg: Message = {
            id: crypto.randomUUID(),
            role: "user",
            content: query,
        };
        const assistantId = crypto.randomUUID();
        const assistantMsg: Message = {
            id: assistantId,
            role: "assistant",
            content: "",
            isStreaming: true,
        };

        setMessages((prev) => [...prev, userMsg, assistantMsg]);
        setIsLoading(true);

        await sendChatMessage(
            query,
            conversationId,
            // onToken
            (token) => {
                setMessages((prev) =>
                    prev.map((m) =>
                        m.id === assistantId ? { ...m, content: m.content + token } : m
                    )
                );
            },
            // onSources
            (sources) => {
                setMessages((prev) =>
                    prev.map((m) => (m.id === assistantId ? { ...m, sources } : m))
                );
            },
            // onCitations
            (citations) => {
                setMessages((prev) =>
                    prev.map((m) => (m.id === assistantId ? { ...m, citations } : m))
                );
            },
            // onDone
            () => {
                setMessages((prev) =>
                    prev.map((m) =>
                        m.id === assistantId ? { ...m, isStreaming: false } : m
                    )
                );
                setIsLoading(false);
            },
            // onError
            (error) => {
                setMessages((prev) =>
                    prev.map((m) =>
                        m.id === assistantId
                            ? {
                                ...m,
                                content: `⚠️ Error: ${error}`,
                                isStreaming: false,
                            }
                            : m
                    )
                );
                setIsLoading(false);
            }
        );
    };

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    };

    return (
        <div className="flex flex-col h-[calc(100vh-64px)]">
            {/* Messages area */}
            <div className="flex-1 overflow-y-auto px-4 py-6">
                <div className="max-w-3xl mx-auto">
                    {messages.length === 0 ? (
                        /* Empty state */
                        <div className="flex flex-col items-center justify-center h-full min-h-[60vh]">
                            <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-blue-500 via-violet-500 to-fuchsia-500 flex items-center justify-center mb-6 shadow-2xl shadow-violet-500/30">
                                <svg
                                    className="w-10 h-10 text-white"
                                    fill="none"
                                    viewBox="0 0 24 24"
                                    strokeWidth={1.5}
                                    stroke="currentColor"
                                >
                                    <path
                                        strokeLinecap="round"
                                        strokeLinejoin="round"
                                        d="M9.75 3.104v5.714a2.25 2.25 0 0 1-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 0 1 4.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15.3M14.25 3.104c.251.023.501.05.75.082M19.8 15.3l-1.57.393A9.065 9.065 0 0 1 12 15a9.065 9.065 0 0 0-6.23.693L5 14.5m14.8.8 1.402 1.402c1.232 1.232.65 3.318-1.067 3.611l-.772.136a17.932 17.932 0 0 1-6.363 0l-.772-.136c-1.717-.293-2.3-2.379-1.067-3.61L5 14.5"
                                    />
                                </svg>
                            </div>
                            <h2 className="text-2xl font-bold text-gray-800 dark:text-gray-100 mb-2">
                                AI Radiology Assistant
                            </h2>
                            <p className="text-gray-500 dark:text-gray-400 text-center max-w-md mb-8">
                                Ask any question about radiology, medical imaging, or diagnostic
                                techniques. Answers include verified scientific citations.
                            </p>

                            {/* Suggestion chips */}
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-xl">
                                {SUGGESTIONS.map((s, i) => (
                                    <button
                                        key={i}
                                        onClick={() => handleSend(s)}
                                        className="text-left p-4 rounded-xl border border-gray-200 dark:border-gray-700 bg-white/50 dark:bg-gray-800/50 hover:bg-gray-50 dark:hover:bg-gray-700/50 hover:border-blue-300 dark:hover:border-blue-600 transition-all text-sm text-gray-700 dark:text-gray-300 hover:shadow-md"
                                    >
                                        <span className="opacity-50 mr-1">💡</span> {s}
                                    </button>
                                ))}
                            </div>
                        </div>
                    ) : (
                        /* Message list */
                        messages.map((msg) => (
                            <MessageBubble
                                key={msg.id}
                                role={msg.role}
                                content={msg.content}
                                citations={msg.citations}
                                isStreaming={msg.isStreaming}
                            />
                        ))
                    )}
                    <div ref={messagesEndRef} />
                </div>
            </div>

            {/* Input area */}
            <div className="border-t border-gray-200/50 dark:border-gray-700/50 bg-white/70 dark:bg-gray-900/70 backdrop-blur-xl px-4 py-4">
                <div className="max-w-3xl mx-auto">
                    <div className="flex items-end gap-3 bg-gray-100 dark:bg-gray-800 rounded-2xl p-2 shadow-inner">
                        <textarea
                            ref={inputRef}
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            onKeyDown={handleKeyDown}
                            placeholder="Ask about radiology, imaging modalities, or diagnostic criteria..."
                            rows={1}
                            className="flex-1 resize-none bg-transparent px-3 py-2.5 text-gray-800 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none text-sm leading-relaxed"
                            style={{ minHeight: "40px", maxHeight: "120px" }}
                        />
                        <button
                            onClick={() => handleSend()}
                            disabled={!input.trim() || isLoading}
                            className="p-3 rounded-xl bg-gradient-to-r from-blue-500 to-violet-600 text-white hover:from-blue-600 hover:to-violet-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all shadow-lg shadow-blue-500/20 hover:shadow-blue-500/40"
                        >
                            {isLoading ? (
                                <svg
                                    className="w-5 h-5 animate-spin"
                                    viewBox="0 0 24 24"
                                    fill="none"
                                >
                                    <circle
                                        className="opacity-25"
                                        cx="12"
                                        cy="12"
                                        r="10"
                                        stroke="currentColor"
                                        strokeWidth="4"
                                    />
                                    <path
                                        className="opacity-75"
                                        fill="currentColor"
                                        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                                    />
                                </svg>
                            ) : (
                                <svg
                                    className="w-5 h-5"
                                    fill="none"
                                    viewBox="0 0 24 24"
                                    strokeWidth={2}
                                    stroke="currentColor"
                                >
                                    <path
                                        strokeLinecap="round"
                                        strokeLinejoin="round"
                                        d="M6 12 3.269 3.125A59.769 59.769 0 0 1 21.485 12 59.768 59.768 0 0 1 3.27 20.875L5.999 12Zm0 0h7.5"
                                    />
                                </svg>
                            )}
                        </button>
                    </div>
                    <p className="text-center text-xs text-gray-400 dark:text-gray-500 mt-2">
                        Responses include AI-generated content. Always verify critical
                        medical information with qualified professionals.
                    </p>
                </div>
            </div>
        </div>
    );
}
