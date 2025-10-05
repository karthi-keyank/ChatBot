# bot/model_manager.py
"""
ModelManager: discover available generative models and allow selection.

Features:
- list_candidate_models(): returns models that advertise generation capability.
- select_model_interactive(): interactive CLI picker that saves choice to .env.
- select_model_by_index(index): programmatic selection (returns chosen model or default).
- simplify_model_name(full_name): helper to extract a short model token to save in .env.

Notes:
- This module talks to the Google Generative AI SDK (genai.list_models()).
- Different SDK/model objects may vary; code defensively checks attributes.
"""

from typing import List, Dict, Optional
import os
import pandas as pd
from dotenv import load_dotenv, set_key
import google.generativeai as genai

# Load .env so we can read/save MODEL key
load_dotenv()


class ModelManager:
    """
    Manage available generative models and user selection.

    Args:
        env_file: path to .env file to persist chosen model (default '.env')
        default_model: fallback model name/token to use if detection fails
    """

    def __init__(self, env_file: str = ".env", default_model: str = "gemini-1.5-flash"):
        self.env_file = env_file
        self.default_model = os.getenv("MODEL", default_model)

    # ----------------- Model discovery -----------------
    def list_candidate_models(self) -> List[Dict[str, str]]:
        """
        Query genai.list_models() and return only models that support generation.

        Returns:
            List of dicts: [{"Model Name": "<full_name>"}, ...]
        """
        candidates: List[Dict[str, str]] = []
        try:
            for model in genai.list_models():
                try:
                    # Some SDKs expose supported_generation_methods; check defensively
                    if hasattr(model, "supported_generation_methods"):
                        methods = getattr(model, "supported_generation_methods", []) or []
                        if "generateContent" in methods or "chat" in methods or "generate" in methods:
                            candidates.append({"Model Name": getattr(model, "name", str(model))})
                    else:
                        # fallback: if model object has 'name' and seems plausible, include it
                        name = getattr(model, "name", None)
                        if name:
                            candidates.append({"Model Name": name})
                except Exception:
                    # ignore problematic model entries, continue listing others
                    continue
        except Exception:
            # If listing fails (network/credential issue), return empty list
            return []

        return candidates

    # ----------------- Helpers -----------------
    @staticmethod
    def simplify_model_name(full_name: str) -> str:
        """
        Convert a full model id like 'projects/..../models/gemini-1.5' to a short token.
        If the name doesn't contain '/', returns as-is.
        """
        if not full_name:
            return full_name
        return full_name.split("/")[-1]

    # ----------------- Selection (interactive) -----------------
    def select_model_interactive(self) -> str:
        """
        Interactive model selection in CLI.
        Shows discovered candidate models, allows user to pick by index,
        saves simplified name into .env under key MODEL.

        Returns:
            chosen model token (string). If no selection or error -> return default_model
        """
        print(f"Current default model (from .env or fallback): {self.default_model}\n")
        candidates = self.list_candidate_models()
        if not candidates:
            print("No generation-capable models discovered. Using default.")
            return self.default_model

        df = pd.DataFrame(candidates).reset_index().rename(columns={"index": "Index"})
        print(df.to_string(index=False))

        try:
            choice = input("\nEnter Index to select a model (or press Enter to keep default): ").strip()
            if choice == "":
                print("No selection made. Keeping default.")
                return self.default_model

            idx = int(choice)
            if 0 <= idx < len(candidates):
                full_name = candidates[idx]["Model Name"]
                token = self.simplify_model_name(full_name)
                # persist to .env
                try:
                    set_key(self.env_file, "MODEL", token)
                except Exception:
                    # If writing .env fails, we still return the token but warn
                    print("Warning: could not write to .env. Selection will not persist.")
                print(f"Selected model: {token}")
                return token
            else:
                print("Invalid index. Using default.")
                return self.default_model
        except ValueError:
            print("Invalid input. Using default.")
            return self.default_model
        except Exception as e:
            print(f"Error during selection: {e}. Using default.")
            return self.default_model

    # ----------------- Selection (programmatic) -----------------
    def select_model_by_index(self, index: int) -> str:
        """
        Programmatically pick a model by index (0-based) from discovered candidates.
        Does NOT persist selection to .env (to avoid unexpected side effects).

        Returns:
            chosen token or default if index invalid/error.
        """
        candidates = self.list_candidate_models()
        if not candidates:
            return self.default_model
        if 0 <= index < len(candidates):
            return self.simplify_model_name(candidates[index]["Model Name"])
        return self.default_model
