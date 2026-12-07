"""Version 2 trial adapter for equivalent Anthropic tool schemas and SQL comments."""

from dataclasses import replace
import re

import runner
from instrument import evaluate as evaluate_v1
from runner import AnthropicAgent

COMBINATORS = {"oneOf", "allOf", "anyOf"}
ARGUMENTS = "tool_arguments"
SQL_PREFIX = re.compile(r"\A(?:\s+|--[^\n]*(?:\n|$)|/\*[\s\S]*?\*/)*")


def strip_sql_prefix(query):
    return SQL_PREFIX.sub("", query, count=1)


def wire_tools(tools):
    wrapped = set()
    outgoing = []
    for tool in tools:
        schema = tool["input_schema"]
        if not (schema.keys() & COMBINATORS):
            outgoing.append(tool)
            continue
        wrapped.add(tool["name"])
        # Keep the original argument schema, including the choice constraints.
        outer = {
            "type": "object", "properties": {ARGUMENTS: schema},
            "required": [ARGUMENTS], "additionalProperties": False,
        }
        outgoing.append({
            **tool,
            "description": tool["description"] + " Put the arguments in tool_arguments.",
            "input_schema": outer,
        })
    return outgoing, wrapped


def rewrap_messages(messages, wrapped):
    return [
        ({**message, "content": [
            ({**block, "input": {ARGUMENTS: block["input"]}}
             if block["type"] == "tool_use" and block["name"] in wrapped else block)
            for block in message["content"]
        ]} if message["role"] == "assistant" and isinstance(message["content"], list) else message)
        for message in messages
    ]


class CompatibleAnthropicAgent(AnthropicAgent):
    def ask(self, unit, system, messages, tools):
        outgoing, wrapped = wire_tools(tools)
        blocks, stop, usage = super().ask(unit, system, rewrap_messages(messages, wrapped), outgoing)
        tool_calls = []
        for block in blocks:
            if block["type"] == "tool_use" and block["name"] in wrapped:
                inner = block["input"].get(ARGUMENTS)
                if not isinstance(inner, dict):
                    raise runner.ProviderError("invalid_wrapped_tool_arguments")
                block = {**block, "input": inner}
            tool_calls.append(block)
        return tool_calls, stop, usage


def evaluate_v2(gym, task, output):
    checks = [
        {**item, "validation_config": {
            **item["validation_config"],
            "query": strip_sql_prefix(item["validation_config"]["query"]),
        }}
        for item in task.checks
    ]
    return evaluate_v1(gym, replace(task, checks=checks), output)


if __name__ == "__main__":
    runner.AnthropicAgent = CompatibleAnthropicAgent
    runner.evaluate = evaluate_v2
    runner.main()

