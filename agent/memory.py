"""Conversation memory for the agent."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ToolCall:
    """Record of a single tool invocation."""

    tool: str
    input_data: dict
    output: str
    success: bool


@dataclass
class Turn:
    """One user-agent exchange."""

    user_message: str
    thought_chain: list[dict] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    final_answer: str = ""


class ConversationMemory:
    """Stores the full conversation, keeping a sliding window for the LLM context."""

    def __init__(self, max_turns: int = 20):
        self.turns: list[Turn] = []
        self._max_turns = max_turns

    def add_turn(self, turn: Turn) -> None:
        self.turns.append(turn)
        if len(self.turns) > self._max_turns:
            self.turns = self.turns[-self._max_turns:]

    def build_context_messages(self) -> list[dict]:
        """Build a list of messages summarizing past exchanges for the LLM."""
        messages: list[dict] = []
        for turn in self.turns[-10:]:
            messages.append({"role": "user", "content": turn.user_message})
            if turn.final_answer:
                messages.append({"role": "assistant", "content": turn.final_answer})
            elif turn.tool_calls:
                summary_parts = []
                for tc in turn.tool_calls[-5:]:
                    status = "OK" if tc.success else "FAIL"
                    out_preview = tc.output[:300] if tc.output else "(empty)"
                    summary_parts.append(f"[{tc.tool} -> {status}] {out_preview}")
                messages.append({
                    "role": "assistant",
                    "content": "Tool calls:\n" + "\n".join(summary_parts),
                })
        return messages

    def clear(self) -> None:
        self.turns.clear()

    def to_dict_list(self) -> list[dict]:
        """Serialize for the API."""
        result = []
        for turn in self.turns:
            result.append({
                "role": "user",
                "message": turn.user_message,
                "tool_calls": [
                    {
                        "tool": tc.tool,
                        "input": tc.input_data,
                        "output": tc.output[:500],
                        "success": tc.success,
                    }
                    for tc in turn.tool_calls
                ],
                "answer": turn.final_answer,
            })
        return result
