"""
LM Studio LLM Client pomocou OpenAI-compatible API.
Podporuje function calling (tools) pre ovládanie robota.
"""

import json
import logging
from typing import Dict, Any, List, Optional, Tuple
from openai import OpenAI

from config.settings import llm_config
from config.prompts import SystemPrompts, ToolDefinitions


logger = logging.getLogger(__name__)


class LMStudioClient:
    """
    Klient pre komunikáciu s LM Studio (OpenAI-compatible API).
    Podporuje konverzáciu a function calling.
    """

    def __init__(self, config=None):
        self.config = config or llm_config
        self.client = OpenAI(
            base_url=self.config.base_url,
            api_key=self.config.api_key,
        )
        self.conversation_history: List[Dict[str, Any]] = []
        self.tools = ToolDefinitions.get_all_tools()
        self.system_prompt = SystemPrompts.DOBOT_CONTROL

    def chat(self, message: str, use_tools: bool = True) -> Tuple[str, Optional[List[Dict]]]:
        """
        Pošle správu do LLM a vráti odpoveď.

        Args:
            message: Správa od používateľa
            use_tools: Použiť function calling?

        Returns:
            Tuple[str, Optional[List]]: (text_odpovede, tool_calls)
        """
        # Pridaj správu do histórie
        self.conversation_history.append({
            "role": "user",
            "content": message
        })

        # Priprav správy
        messages = [
            {"role": "system", "content": self.system_prompt}
        ] + self.conversation_history

        try:
            # Volanie API
            if use_tools:
                response = self.client.chat.completions.create(
                    model=self.config.model_name,
                    messages=messages,
                    tools=self.tools,
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                )
            else:
                response = self.client.chat.completions.create(
                    model=self.config.model_name,
                    messages=messages,
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                )

            assistant_message = response.choices[0].message

            # Ulož odpoveď do histórie
            msg_dict = {
                "role": "assistant",
                "content": assistant_message.content,
            }

            # Ak sú tool calls, pridaj ich
            if assistant_message.tool_calls:
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    }
                    for tc in assistant_message.tool_calls
                ]

            self.conversation_history.append(msg_dict)

            # Vráť obsah a tool calls
            content = assistant_message.content or ""
            tool_calls = None

            if assistant_message.tool_calls:
                tool_calls = [
                    {
                        "name": tc.function.name,
                        "arguments": json.loads(tc.function.arguments),
                        "id": tc.id
                    }
                    for tc in assistant_message.tool_calls
                ]

            return content, tool_calls

        except Exception as e:
            logger.error(f"Chyba pri komunikácii s LLM: {e}")
            return f"Prepáč, nastala chyba: {str(e)}", None

    def send_tool_result(self, tool_call_id: str, result: Dict[str, Any]) -> str:
        """
        Pošle výsledok tool callu späť do LLM.

        Args:
            tool_call_id: ID tool callu
            result: Výsledok funkcie

        Returns:
            str: Finálna odpoveď LLM
        """
        # Pridaj výsledok do histórie
        self.conversation_history.append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": json.dumps(result)
        })

        try:
            response = self.client.chat.completions.create(
                model=self.config.model_name,
                messages=[
                    {"role": "system", "content": self.system_prompt}
                ] + self.conversation_history,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )

            final_content = response.choices[0].message.content or ""

            # Ulož do histórie
            self.conversation_history.append({
                "role": "assistant",
                "content": final_content
            })

            return final_content

        except Exception as e:
            logger.error(f"Chyba pri odosielaní výsledku: {e}")
            return f"Operácia dokončená, ale nastala chyba v komunikácii: {str(e)}"

    def chat_simple(self, user_message: str, system_prompt: str,
                    max_tokens: int = 10) -> str:
        """
        Jednoduchý one-shot call bez histórie a bez tools.
        Používa sa napr. na extrakciu kľúčového slova.
        """
        try:
            response = self.client.chat.completions.create(
                model=self.config.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_message},
                ],
                temperature=0.3,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"Chyba chat_simple: {e}")
            return ""

    def clear_history(self):
        """Vymaže históriu konverzácie."""
        self.conversation_history = []
        logger.info("História konverzácie vymazaná")

    def set_system_prompt(self, prompt: str):
        """Zmení systémový prompt."""
        self.system_prompt = prompt
        logger.info("Systémový prompt aktualizovaný")