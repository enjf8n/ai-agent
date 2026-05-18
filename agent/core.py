"""ReAct-style agent loop: Think -> Act -> Observe -> Repeat."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import AsyncIterator

from agent.memory import ConversationMemory, ToolCall, Turn
from agent.prompts.system import AGENT_SYSTEM_PROMPT, OSINT_CONTEXT, WEBDEV_CONTEXT
from agent.providers.base import BaseLLMProvider
from agent.tools.base import ToolResult
from agent.tools.registry import ToolRegistry


@dataclass
class AgentEvent:
    """Events emitted by the agent loop for the UI to consume."""

    kind: str  # thought, tool_call, tool_result, answer, error, status
    data: dict = field(default_factory=dict)


class Agent:
    """The main agent that receives tasks and uses tools to solve them."""

    def __init__(
        self,
        provider: BaseLLMProvider,
        registry: ToolRegistry,
        memory: ConversationMemory | None = None,
        max_iterations: int = 15,
    ):
        self.provider = provider
        self.registry = registry
        self.memory = memory or ConversationMemory()
        self.max_iterations = max_iterations

    def _build_system_prompt(self, user_msg: str) -> str:
        tool_desc = self.registry.tool_descriptions()
        base = AGENT_SYSTEM_PROMPT.format(tool_descriptions=tool_desc)

        lower = user_msg.lower()
        osint_keywords = [
            "osint", "whois", "dns", "ip", "username", "reconnaissance",
            "recon", "footprint", "dorking", "harvester", "sherlock",
            "subdomain", "nmap", "scan",
        ]
        webdev_keywords = [
            "website", "site", "landing", "html", "css", "frontend",
            "webpage", "web page", "portfolio", "blog",
            "сайт", "лендинг", "страниц", "верстк",
        ]

        if any(kw in lower for kw in osint_keywords):
            base += "\n" + OSINT_CONTEXT
        if any(kw in lower for kw in webdev_keywords):
            base += "\n" + WEBDEV_CONTEXT

        return base

    def _parse_response(self, raw: str) -> dict | None:
        """Extract JSON from the LLM response, tolerating markdown fences."""
        raw = raw.strip()

        # Try direct parse first
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

        # Try extracting from ```json ... ``` blocks
        pattern = r"```(?:json)?\s*\n?(.*?)\n?\s*```"
        match = re.search(pattern, raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass

        # Try finding the first { ... } block
        depth = 0
        start = -1
        for i, ch in enumerate(raw):
            if ch == "{":
                if depth == 0:
                    start = i
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0 and start >= 0:
                    try:
                        return json.loads(raw[start : i + 1])
                    except json.JSONDecodeError:
                        break

        return None

    async def run(self, user_message: str) -> AsyncIterator[AgentEvent]:
        """Execute the full agent loop, yielding events for the UI."""
        turn = Turn(user_message=user_message)

        system_prompt = self._build_system_prompt(user_message)
        context_msgs = self.memory.build_context_messages()

        messages = [
            {"role": "system", "content": system_prompt},
            *context_msgs,
            {"role": "user", "content": user_message},
        ]

        yield AgentEvent(kind="status", data={"message": "Thinking..."})

        for iteration in range(self.max_iterations):
            try:
                raw_response = await self.provider.generate(messages, temperature=0.2)
            except Exception as exc:
                yield AgentEvent(kind="error", data={"message": f"LLM error: {exc}"})
                return

            parsed = self._parse_response(raw_response)
            if parsed is None:
                # If the model just gave a plain text answer, treat it as final
                if iteration > 0 or len(raw_response) > 50:
                    turn.final_answer = raw_response
                    self.memory.add_turn(turn)
                    yield AgentEvent(kind="answer", data={"answer": raw_response})
                    return

                yield AgentEvent(
                    kind="error",
                    data={"message": "Failed to parse agent response. Retrying..."},
                )
                messages.append({
                    "role": "assistant",
                    "content": raw_response,
                })
                messages.append({
                    "role": "user",
                    "content": (
                        "Your response was not valid JSON. "
                        "Please respond ONLY with a JSON object as described in your instructions."
                    ),
                })
                continue

            thought = parsed.get("thought", "")
            action = parsed.get("action", "")
            action_input = parsed.get("action_input", {})

            if thought:
                turn.thought_chain.append({"thought": thought, "action": action})
                yield AgentEvent(kind="thought", data={"thought": thought, "iteration": iteration + 1})

            # Final answer
            if action == "final_answer":
                answer = action_input.get("answer", "") if isinstance(action_input, dict) else str(action_input)
                turn.final_answer = answer
                self.memory.add_turn(turn)
                yield AgentEvent(kind="answer", data={"answer": answer})
                return

            # Tool call
            tool = self.registry.get(action)
            if tool is None:
                yield AgentEvent(
                    kind="error",
                    data={"message": f"Unknown tool: {action}"},
                )
                messages.append({"role": "assistant", "content": raw_response})
                messages.append({
                    "role": "user",
                    "content": (
                        f"Tool '{action}' does not exist. "
                        f"Available tools: {', '.join(t.name for t in self.registry.all_tools())}. "
                        "Or use 'final_answer' to respond directly."
                    ),
                })
                continue

            yield AgentEvent(
                kind="tool_call",
                data={"tool": action, "input": action_input, "iteration": iteration + 1},
            )

            if isinstance(action_input, dict):
                result: ToolResult = await tool.run(**action_input)
            else:
                result = ToolResult(success=False, output="", error="action_input must be a JSON object")

            tc = ToolCall(
                tool=action,
                input_data=action_input if isinstance(action_input, dict) else {},
                output=result.output,
                success=result.success,
            )
            turn.tool_calls.append(tc)

            yield AgentEvent(
                kind="tool_result",
                data={
                    "tool": action,
                    "success": result.success,
                    "output": result.output[:2000],
                    "error": result.error,
                },
            )

            # Feed the result back into the conversation
            observation = f"Tool `{action}` result:\n"
            if result.success:
                observation += result.output[:4000]
            else:
                observation += f"ERROR: {result.error}\n{result.output[:2000]}"

            messages.append({"role": "assistant", "content": raw_response})
            messages.append({"role": "user", "content": observation})

        # Max iterations reached
        turn.final_answer = "(Agent reached maximum iterations)"
        self.memory.add_turn(turn)
        yield AgentEvent(
            kind="answer",
            data={"answer": "I've reached the maximum number of steps. Here's what I found so far based on the tool results above."},
        )
