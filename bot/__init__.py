"""
bot package initializer.

This package contains all core components of the chatbot system:
- ChatBot: Main chat loop logic
- ModelManager: Handles model listing and selection
- HistoryManager: Manages saving/loading chat history
- utils: Color codes, spinner animation, and helper functions
"""

import os
from dotenv import load_dotenv, set_key
import google.generativeai as genai
from . import utils

# --- Load API key from .env ---
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY or API_KEY == 'YOUR_API_KEY':
    print(f"{utils.BOLD}{utils.RED}❌ GOOGLE_API_KEY missing in .env file. Please add it to your project root .env{utils.RESET}")
    API_KEY = input(f"{utils.YELLOW}Enter your API_KEY: {utils.RESET}")
    set_key(".env","GOOGLE_API_KEY",API_KEY)

# --- Configure Gemini SDK globally ---
genai.configure(api_key=API_KEY)
print("✅ Gemini API configured successfully.\n")

# --- Exports ---
from .chat_bot import ChatBot
from .model_manager import ModelManager
from .history_manager import HistoryManager
from . import utils

__all__ = ["ChatBot", "ModelManager", "HistoryManager", "utils"]
