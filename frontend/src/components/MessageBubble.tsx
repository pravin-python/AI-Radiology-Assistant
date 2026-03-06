"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import type { Citation } from "@/lib/api";

interface MessageBubbleProps {
    role: "user" | "assistant";
    content: string;
    citations?: Citation[];
    isStreaming?: boolean;
}

export default function MessageBubble({
    role,
    content,
    citations,
    isStreaming,
}: MessageBubbleProps) {
    const isUser = role === "user";

    return (
        <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-4`}>
            <div
                className={`max-w-[80%] rounded-2xl px-5 py-4 shadow-lg transition-all ${isUser
                        ? "bg-gradient-to-br from-blue-600 to-indigo-700 text-white"
                        : "bg-white/80 dark:bg-gray-800/80 backdrop-blur-md text-gray-800 dark:text-gray-100 border border-gray-200/50 dark:border-gray-700/50"
                    }`}
            >
                {/* Avatar + Role label */}
                <div className="flex items-center gap-2 mb-2">
                    <div
                        className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${isUser
                                ? "bg-white/20 text-white"
                                : "bg-gradient-to-br from-emerald-400 to-cyan-500 text-white"
                            }`}
                    >
                        {isUser ? "U" : "AI"}
                    </div>
                    <span className="text-xs font-semibold opacity-70 uppercase tracking-wider">
                        {isUser ? "You" : "Radiology AI"}
                    </span>
                    {isStreaming && (
                        <span className="inline-flex ml-2">
                            <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                            <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-bounce ml-0.5" style={{ animationDelay: "150ms" }} />
                            <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-bounce ml-0.5" style={{ animationDelay: "300ms" }} />
                        </span>
                    )}
                </div>

                {/* Message body */}
                <div className="prose prose-sm dark:prose-invert max-w-none leading-relaxed">
                    <ReactMarkdown>{content}</ReactMarkdown>
                </div>

                {/* Citations */}
                {citations && citations.length > 0 && (
                    <div className="mt-4 pt-3 border-t border-gray-200/30 dark:border-gray-600/30">
                        <p className="text-xs font-semibold uppercase tracking-wider opacity-60 mb-2">
                            📚 References
                        </p>
                        <div className="space-y-2">
                            {citations.map((c, i) => (
                                <div
                                    key={i}
                                    className="text-xs p-2.5 rounded-lg bg-gray-50/50 dark:bg-gray-900/50 border border-gray-200/30 dark:border-gray-700/30"
                                >
                                    <p className="font-medium text-gray-800 dark:text-gray-200">
                                        [{i + 1}] {c.title}
                                    </p>
                                    {c.authors.length > 0 && (
                                        <p className="text-gray-500 dark:text-gray-400 mt-0.5">
                                            {c.authors.slice(0, 3).join(", ")}
                                            {c.authors.length > 3 && " et al."}
                                        </p>
                                    )}
                                    <div className="flex flex-wrap gap-2 mt-1">
                                        {c.journal && (
                                            <span className="text-gray-500 dark:text-gray-400">
                                                {c.journal} {c.year && `(${c.year})`}
                                            </span>
                                        )}
                                        {c.verified && (
                                            <span className="inline-flex items-center text-emerald-600 dark:text-emerald-400">
                                                ✓ Verified
                                            </span>
                                        )}
                                    </div>
                                    {c.url && (
                                        <a
                                            href={c.url}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="text-blue-500 hover:underline mt-1 inline-block"
                                        >
                                            View source →
                                        </a>
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}
