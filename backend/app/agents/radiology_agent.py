"""
LangChain Agent for radiology assistant.

Implements a tool-calling agent that:
- Selects appropriate tools based on user query
- Maintains conversation memory
- Supports streaming output
- Works with Claude, Gemini, or Groq as the LLM backbone
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.config.settings import settings
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    Source,
    SourceType,
    StreamChunk,
)
from app.rag.retriever import RadiologyRetriever
from app.services.citation_validator import CitationValidator
from app.tools.exa_tool import ExaSearchTool
from app.tools.pubmed_tool import PubMedTool
from app.tools.semantic_scholar_tool import SemanticScholarTool
from app.tools.tavily_tool import TavilySearchTool
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── System prompt ──────────────────────────────────────────

AGENT_SYSTEM_PROMPT = """\
You are an expert AI radiology assistant with access to multiple research tools.
Your role is to provide accurate, evidence-based answers about radiology
and medical imaging.

Guidelines:
1. ALWAYS use your tools to find relevant information before answering.
2. For clinical questions, search PubMed first for peer-reviewed evidence.
3. For general radiology concepts, use the knowledge retriever.
4. Cross-reference findings using Semantic Scholar for citation data.
5. Use web search (Tavily/Exa) only for recent guidelines or protocols.
6. Cite EVERY claim with a numbered reference [1], [2], etc.
7. At the end, list all references with title, authors, journal, year, DOI/PMID.
8. Be precise and avoid speculation. If evidence is insufficient, say so.
9. For imaging findings, describe modality-specific characteristics.
10. Never fabricate citations — only cite sources returned by your tools.
"""


def _get_llm(with_tools: bool = True):
    """Create the LLM with tool-calling capability."""
    provider = settings.default_llm_provider

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model="claude-sonnet-4-20250514",
            anthropic_api_key=settings.anthropic_api_key,
            temperature=0.2,
            max_tokens=4096,
        )
    elif provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=settings.google_api_key,
            temperature=0.2,
            max_output_tokens=4096,
        )
    else:  # groq
        from langchain_groq import ChatGroq

        return ChatGroq(
            model="llama-3.3-70b-versatile",
            groq_api_key=settings.groq_api_key,
            temperature=0.2,
            max_tokens=4096,
        )


class RadiologyAgent:
    """LangChain agent with tool selection and citation verification."""

    def __init__(self) -> None:
        self.tools = self._build_tools()
        self.citation_validator = CitationValidator()
        self.retriever = RadiologyRetriever()

    @staticmethod
    def _build_tools() -> list:
        return [
            PubMedTool(),
            SemanticScholarTool(),
            TavilySearchTool(),
            ExaSearchTool(),
        ]

    def _build_prompt(self) -> ChatPromptTemplate:
        return ChatPromptTemplate.from_messages(
            [
                ("system", AGENT_SYSTEM_PROMPT),
                MessagesPlaceholder("chat_history", optional=True),
                ("human", "{input}"),
                MessagesPlaceholder("agent_scratchpad"),
            ]
        )

    async def _get_context(self, query: str) -> tuple[str, list[Source]]:
        """Retrieve context from vector store."""
        docs = await self.retriever.ainvoke(query)
        sources: list[Source] = []
        context_parts: list[str] = []

        for i, doc in enumerate(docs, 1):
            context_parts.append(
                f"[Vector DB Result {i}] {doc.page_content[:500]}"
            )
            sources.append(
                Source(
                    source_type=SourceType.VECTOR_DB,
                    title=doc.metadata.get("publication", ""),
                    content=doc.page_content[:300],
                    url=doc.metadata.get("source", ""),
                    score=doc.metadata.get("score", 0.0),
                )
            )

        return "\n\n".join(context_parts), sources

    async def run(self, request: ChatRequest) -> ChatResponse:
        """Execute agent with tools (non-streaming)."""
        import time

        t0 = time.perf_counter()

        # Get vector DB context
        context, sources = await self._get_context(request.query)

        # Build the agent with tools
        llm = _get_llm()
        llm_with_tools = llm.bind_tools(self.tools)

        # Build conversation history
        messages: list[Any] = [SystemMessage(content=AGENT_SYSTEM_PROMPT)]

        for msg in request.history[-10:]:  # Keep last 10 messages
            if msg.role.value == "user":
                messages.append(HumanMessage(content=msg.content))
            elif msg.role.value == "assistant":
                messages.append(AIMessage(content=msg.content))

        # Add context and current query
        enriched_query = (
            f"Context from knowledge base:\n{context}\n\n"
            f"User question: {request.query}"
            if context
            else request.query
        )
        messages.append(HumanMessage(content=enriched_query))

        # Run LLM with tools (iterative tool calling)
        max_iterations = 5
        for _ in range(max_iterations):
            response = await llm_with_tools.ainvoke(messages)
            messages.append(response)

            # Check if the model wants to call tools
            if not response.tool_calls:
                break

            # Execute tool calls
            for tool_call in response.tool_calls:
                tool = next(
                    (t for t in self.tools if t.name == tool_call["name"]),
                    None,
                )
                if tool:
                    tool_result = await tool.ainvoke(tool_call["args"])
                    from langchain_core.messages import ToolMessage

                    messages.append(
                        ToolMessage(
                            content=str(tool_result),
                            tool_call_id=tool_call["id"],
                        )
                    )

        answer = response.content if isinstance(response.content, str) else ""

        # Validate citations
        citations = await self.citation_validator.validate(answer)

        latency = (time.perf_counter() - t0) * 1000
        return ChatResponse(
            conversation_id=request.conversation_id,
            answer=answer,
            citations=citations,
            sources=sources,
            model_used=settings.default_llm_provider,
            latency_ms=round(latency, 1),
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        """Execute agent with streaming output."""
        # Get vector DB context
        context, sources = await self._get_context(request.query)

        llm = _get_llm()

        # For streaming, we use direct LLM call with context
        messages: list[Any] = [SystemMessage(content=AGENT_SYSTEM_PROMPT)]

        for msg in request.history[-10:]:
            if msg.role.value == "user":
                messages.append(HumanMessage(content=msg.content))
            elif msg.role.value == "assistant":
                messages.append(AIMessage(content=msg.content))

        enriched_query = (
            f"Context from knowledge base:\n{context}\n\n"
            f"User question: {request.query}"
            if context
            else request.query
        )
        messages.append(HumanMessage(content=enriched_query))

        # Stream tokens
        full_answer = ""
        async for chunk in llm.astream(messages):
            token = chunk.content if isinstance(chunk.content, str) else ""
            if token:
                full_answer += token
                yield StreamChunk(event="token", data=token)

        # Send sources
        yield StreamChunk(
            event="sources",
            data=json.dumps([s.model_dump() for s in sources]),
        )

        # Validate and send citations
        citations = await self.citation_validator.validate(full_answer)
        yield StreamChunk(
            event="citations",
            data=json.dumps(
                [c.model_dump() for c in citations]
            ),
        )

        yield StreamChunk(event="done", data="")
