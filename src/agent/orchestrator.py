"""Main LLM orchestrator — wires GPT-4o + tools into a LangGraph ReAct agent."""
from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from src.agent.prompts import SYSTEM_PROMPT
from src.agent.tools import ALL_TOOLS

load_dotenv()


class AutoCareAgent:
    """Wraps a stateful chat agent over GPT-4o."""

    def __init__(self, current_branch_id: str = "delhi", model: str | None = None) -> None:
        self.current_branch_id = current_branch_id
        model = model or os.getenv("OPENAI_MODEL", "gpt-4o")
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Copy .env.example to .env and set your key."
            )
        self.llm = ChatOpenAI(model=model, temperature=0)
        self.system_message = SystemMessage(
            content=SYSTEM_PROMPT.format(current_branch_id=current_branch_id)
        )
        # LangGraph 1.x ReAct agent — replaces the older AgentExecutor.
        self.app = create_react_agent(self.llm, ALL_TOOLS)

    # ------------------------------------------------------------------
    def chat(self, user_message: str, history: list[dict[str, str]] | None = None) -> dict[str, Any]:
        """Run a single turn. `history` is an optional list of {role, content}.

        Returns {"answer": str, "tool_calls": [...]} where tool_calls is a flat
        log of which tools were invoked (for the UI to show transparency cards).
        """
        msgs: list[Any] = [self.system_message]
        for m in history or []:
            role = m.get("role")
            content = m.get("content", "")
            if role == "user":
                msgs.append(HumanMessage(content=content))
            else:
                from langchain_core.messages import AIMessage

                msgs.append(AIMessage(content=content))
        msgs.append(HumanMessage(content=user_message))

        result = self.app.invoke({"messages": msgs})

        all_msgs = result.get("messages", [])
        tool_calls: list[dict[str, Any]] = []
        final_answer = ""
        for m in all_msgs:
            mtype = type(m).__name__
            # Capture tool invocations
            if hasattr(m, "tool_calls") and m.tool_calls:
                for tc in m.tool_calls:
                    tool_calls.append(
                        {
                            "name": tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", ""),
                            "args": tc.get("args") if isinstance(tc, dict) else getattr(tc, "args", {}),
                        }
                    )
            # Capture tool results (ToolMessage)
            if mtype == "ToolMessage":
                # Append the result to the last tool_call entry that doesn't have one yet
                for tc in reversed(tool_calls):
                    if "result" not in tc:
                        tc["result"] = getattr(m, "content", "")
                        break
            # Final assistant message
            if mtype == "AIMessage":
                content = getattr(m, "content", "")
                if isinstance(content, str) and content.strip():
                    final_answer = content
        return {"answer": final_answer, "tool_calls": tool_calls}
