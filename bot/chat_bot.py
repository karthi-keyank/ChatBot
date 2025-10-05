# bot/chat_bot.py
"""
ChatBot class: main CLI loop + integration with the Generative API.

Responsibilities:
- Manage conversation loop and commands (/help, /clear, /quit, /history)
- Run API calls in a worker thread and show a spinner in a separate thread
- Maintain and persist chat history via HistoryManager
- Execute simple shell commands (`dir` / `ls`) safely via helper
"""

from typing import Any, Dict, List, Optional
import os
import threading
import subprocess
import time

# relative imports from the bot package
from .history_manager import HistoryManager
from . import utils

# The SDK import (kept here so this file is the single place dealing with the model)
import google.generativeai as genai


class ChatBot:
    """
    ChatBot - CLI chatbot wrapper around a generative model.

    Args:
        model_name: model id/name (gemini-... or other)
        max_history: how many latest messages to keep & persist
    """

    def __init__(self, model_name: str, max_history: int = 50):
        self.model_name = model_name
        self.max_history = max_history

        # History manager handles load/save to JSON file
        self.history_manager = HistoryManager()

        # Load previous history (keep only last max_history entries)
        full_history = self.history_manager.load()
        self.memory_history: List[Dict[str, Any]] = full_history[-self.max_history:] if full_history else []

        # Initialize the generative model & chat session (SDK-specific)
        self.model = genai.GenerativeModel(model_name)
        # start_chat expects history in the SDK-specific format; we pass our memory_history
        self.chat = self.model.start_chat(history=self.memory_history)

        # CLI running flag
        self.running = True

        # command mapping: each command must return bool (True -> continue, False -> exit)
        self.commands = {
            "/quit": {"function": self._cmd_quit, "description": "Exit the chatbot."},
            "/clear": {"function": self._cmd_clear, "description": "Clear chat history."},
            "/help": {"function": self._cmd_help, "description": "Show this help message."},
            "/history": {"function": self._cmd_history, "description": "Print last N messages."},
        }

    # ----------------- Command handlers -----------------
    def _cmd_quit(self) -> bool:
        print(f"{utils.YELLOW}🤖 Bot: Come Again......{utils.RESET}")
        return False

    def _cmd_clear(self) -> bool:
        # Clear chat both in-memory and on-disk
        try:
            # clear SDK chat history if present
            if hasattr(self.chat, "history"):
                self.chat.history = []
        except Exception:
            # ignore SDK internals if not accessible
            pass

        self.memory_history.clear()
        self.history_manager.save([])
        os.system("cls" if os.name == "nt" else "clear")
        print(f"{utils.YELLOW}🤖 Bot: Chat history cleared.{utils.RESET}")
        return True

    def _cmd_help(self) -> bool:
        print(f"{utils.CYAN}🤖 Bot: Available commands:{utils.RESET}")
        for cmd, meta in self.commands.items():
            print(f"  {cmd}: {meta['description']}")
        return True

    def _cmd_history(self) -> bool:
        print(f"{utils.CYAN}🤖 Bot: Last {len(self.memory_history)} saved messages:{utils.RESET}")
        for i, msg in enumerate(self.memory_history, 1):
            role = msg.get("role", "unknown")
            parts = msg.get("parts", [])
            text = " ".join(parts) if isinstance(parts, list) else str(parts)
            color = utils.GREEN if role == "user" else utils.CYAN
            print(f"{color}[{i}] {role}: {text}{utils.RESET}")
        return True

    # ----------------- Internal helpers -----------------
    def _execute_shell_command(self, cmd_name: str) -> str:
        """
        Execute a very simple shell command and return stdout (safe wrapper).
        Only used for 'dir' / 'ls' convenience in CLI.
        """
        try:
            cmd = "dir" if os.name == "nt" else "ls -la"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
            output = result.stdout.strip() or result.stderr.strip()
            return output
        except Exception as e:
            return f"Error executing command: {e}"

    def _trim_and_save_history(self) -> None:
        """Trim memory_history to last max_history entries and persist to disk."""
        if len(self.memory_history) > self.max_history:
            self.memory_history = self.memory_history[-self.max_history :]
        self.history_manager.save(self.memory_history)

    def _api_worker(self, prompt: str, response_container: Dict[str, Optional[Any]], stop_event: threading.Event) -> None:
        """
        Worker that sends the message to the model and stores result in response_container.
        stop_event is set in the finally block to signal completion to spinner.
        """
        try:
            response_container["response"] = self.chat.send_message(prompt)
        except Exception as e:
            response_container["error"] = e
        finally:
            # signal spinner and main thread that API call finished
            stop_event.set()

    # ----------------- Main loop -----------------
    def run(self) -> None:
        """
        Start the CLI loop. Handles user input, commands, and model queries.
        Spinner runs in its own thread while API call is in progress.
        """
        print(f"{utils.YELLOW}{'-'*40}{utils.RESET}")
        print(f"{utils.CYAN}Chat starting with model: {self.model_name}{utils.RESET}")
        print(f"{utils.CYAN}Type '/help' for commands.{utils.RESET}")
        print(f"{utils.YELLOW}{'-'*40}{utils.RESET}")

        while self.running:
            try:
                user_input = input(f"{utils.GREEN}👤 You: {utils.RESET}")
            except (KeyboardInterrupt, EOFError):
                print()  # move to next line nicely
                break

            if not user_input or not user_input.strip():
                # ignore empty input (avoids accidental sends)
                continue

            # ---- command handling ----
            if user_input.startswith("/"):
                command = user_input.lower()
                meta = self.commands.get(command)
                if meta:
                    cont = meta["function"]()
                    if not cont:
                        break
                else:
                    print(f"{utils.YELLOW}🤖 Bot: Unknown command. Type '/help'.{utils.RESET}")
                continue

            # ---- simple shell command convenience ----
            if user_input.lower() in ("dir", "ls"):
                output = self._execute_shell_command(user_input.lower())
                print(f"{utils.CYAN}🤖 Bot (CMD output):\n{output}{utils.RESET}")
                # save both user and bot messages
                self.memory_history.append({"role": "user", "parts": [user_input]})
                self.memory_history.append({"role": "bot", "parts": [output]})
                self._trim_and_save_history()
                continue

            # ---- talk to the model ----
            stop_event = threading.Event()
            response_container: Dict[str, Optional[Any]] = {"response": None, "error": None}

            # start API thread
            api_thread = threading.Thread(target=self._api_worker, args=(user_input, response_container, stop_event))
            api_thread.start()

            # start spinner thread (uses utils.loading_animation)
            spinner_thread = threading.Thread(target=utils.loading_animation, args=(stop_event,))
            spinner_thread.start()

            # wait for API to finish
            try:
                api_thread.join()
            except KeyboardInterrupt:
                # If user interrupts, set stop event so spinner quits, then break cleanly
                stop_event.set()
                spinner_thread.join(timeout=1)
                print()
                break

            # ensure spinner stopped
            spinner_thread.join()

            # ---- handle API response ----
            if response_container.get("error"):
                err = response_container["error"]
                print(f"{utils.RED}An error occurred while contacting model: {err}{utils.RESET}")
                # Do not immediately exit on API error; go to next loop iteration
                # (But if you want to stop, set self.running = False)
                continue

            model_response = response_container.get("response")
            # safe extraction: some SDKs return `.text`, others structured objects
            bot_text = getattr(model_response, "text", None)
            if not bot_text:
                # fallback: try common attributes or str()
                if hasattr(model_response, "content"):
                    bot_text = str(model_response.content)
                else:
                    bot_text = str(model_response)

           # 1️⃣ Convert escaped ANSI sequences into real ones
            ansi_fixed = utils.interpret_ansi_sequences(bot_text)

            # 2️⃣ Then apply your markdown/color-tag formatting
            formatted_text = utils.format_bot_text(ansi_fixed)


            # Print label on one line, and the response body on the next line for readability.
            # Label keeps cyan; body uses formatted_text (which contains its own color codes).
            print(f"{utils.CYAN}🤖 Bot:{utils.RESET}\n{formatted_text}")

           # Save messages using SDK-acceptable roles (user/model)
            self.memory_history.append({"role": "user", "parts": [user_input]})
            self.memory_history.append({"role": "model", "parts": [bot_text]})

            self._trim_and_save_history()


        # cleanup actions on exit
        try:
            # persist whatever is in memory before quitting
            self.history_manager.save(self.memory_history)
        except Exception:
            pass

        print(f"{utils.YELLOW}Session ended. Bye!{utils.RESET}")

