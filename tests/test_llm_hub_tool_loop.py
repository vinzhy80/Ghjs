import json
import unittest
from unittest.mock import patch

from engine import llm_hub


class DirectChatToolLoopTests(unittest.TestCase):
    def test_direct_chat_completes_nine_sequential_cli_tool_rounds(self):
        responses = []
        for index in range(9):
            responses.append({
                "choices": [{
                    "message": {
                        "content": "",
                        "tool_calls": [{
                            "id": f"call_{index + 1}",
                            "type": "function",
                            "function": {
                                "name": "run_studio_cli",
                                "arguments": json.dumps({
                                    "args": ["qa-step", str(index + 1)],
                                }),
                            },
                        }],
                    },
                }],
                "usage": {"total_tokens": 1},
            })
        responses.append({
            "choices": [{
                "message": {
                    "content": "ALL_NINE_STEPS_COMPLETE",
                    "tool_calls": [],
                },
            }],
            "usage": {"total_tokens": 1},
        })

        with patch.object(
            llm_hub, "_endpoint", return_value=("https://provider.invalid/chat", {})
        ), patch.object(
            llm_hub, "_post_json", side_effect=responses
        ) as request, patch.object(
            llm_hub, "_execute_tool", return_value='{"status":"ok"}'
        ) as execute:
            result = llm_hub.direct_chat(
                provider="openai",
                model="qa-model",
                handoff={"messages": [], "system": "test system"},
                user_prompt="Run the nine sequential production steps.",
                tools=True,
                cfg={"test": True},
                workspace="qa_project",
            )

        self.assertEqual(execute.call_count, 9)
        self.assertEqual(request.call_count, 10)
        self.assertEqual(result["content"], "ALL_NINE_STEPS_COMPLETE")
        self.assertEqual(len(result["tool_steps"]), 9)
        self.assertEqual(
            [call.args[1]["args"][1] for call in execute.call_args_list],
            [str(index) for index in range(1, 10)],
        )


    def test_streaming_direct_chat_completes_nine_sequential_cli_tool_rounds(self):
        responses = []
        for index in range(9):
            responses.append({
                "content": "",
                "reasoning": "",
                "tokens": 1,
                "tool_calls": [{
                    "id": f"stream_call_{index + 1}",
                    "name": "run_studio_cli",
                    "arguments": {"args": ["qa-step", str(index + 1)]},
                }],
            })
        responses.append({
            "content": "STREAMED_ALL_NINE_STEPS_COMPLETE",
            "reasoning": "",
            "tokens": 1,
            "tool_calls": [],
        })

        with patch.object(
            llm_hub, "_endpoint", return_value=("https://provider.invalid/chat", {})
        ), patch.object(
            llm_hub, "_stream_openai", side_effect=responses
        ) as stream, patch.object(
            llm_hub, "_execute_tool", return_value='{"status":"ok"}'
        ) as execute:
            result = llm_hub.direct_chat(
                provider="openai",
                model="qa-model",
                handoff={"messages": [], "system": "test system"},
                user_prompt="Run the nine sequential production steps.",
                tools=True,
                on_delta=lambda _delta: None,
                cfg={"test": True},
                workspace="qa_project",
            )

        self.assertEqual(execute.call_count, 9)
        self.assertEqual(stream.call_count, 10)
        self.assertEqual(result["content"], "STREAMED_ALL_NINE_STEPS_COMPLETE")
        self.assertEqual(len(result["tool_steps"]), 9)
        self.assertEqual(
            [call.args[1]["args"][1] for call in execute.call_args_list],
            [str(index) for index in range(1, 10)],
        )


if __name__ == "__main__":
    unittest.main()
