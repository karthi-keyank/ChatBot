import json
import os
import sys
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from bot.telegram_bot import ChatBot
from dotenv import load_dotenv

# --- Load Environment Variables ---
load_dotenv()

# --- 1. Securely get keys ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
# This can be None. If it is, the bot will check for user-specific keys.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") 

if not TELEGRAM_BOT_TOKEN:
    print("CRITICAL ERROR: TELEGRAM_BOT_TOKEN is not set in your .env file.")
    sys.exit(1)

# --- Shared settings & State Management ---
chosen_model = 'gemini-2.5-flash'
user_bots = {}      
user_states = {}    
history_dir = "user_histories"
# --- NEW: Directory to store user API keys ---
api_key_dir = "user_api_keys"

# Create directories if they don't exist
os.makedirs(history_dir, exist_ok=True)
os.makedirs(api_key_dir, exist_ok=True)


# --- NEW: Helper functions to save and load API keys ---
def save_api_key(user_id: int, api_key: str):
    """Saves a user's API key to a dedicated JSON file."""
    path = os.path.join(api_key_dir, f"key_{user_id}.json")
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"api_key": api_key}, f)
    except IOError as e:
        print(f"Error saving API key for user {user_id}: {e}")

def load_api_key(user_id: int) -> str | None:
    """Loads a user's API key from their dedicated JSON file."""
    path = os.path.join(api_key_dir, f"key_{user_id}.json")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("api_key")
        except (json.JSONDecodeError, IOError):
            return None
    return None
# --- End of new helper functions ---


def load_history(user_id: int) -> list:
    """Loads and sanitizes a user's chat history from their JSON file."""
    path = os.path.join(history_dir, f"history_{user_id}.json")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                history_data = json.load(f)
                sanitized_history = []
                for entry in history_data:
                    if isinstance(entry, dict) and 'role' in entry:
                        if entry['role'] not in ['user', 'model']:
                            entry['role'] = 'model'
                        sanitized_history.append(entry)
                return sanitized_history
        except (json.JSONDecodeError, IOError):
            return []
    return []

def save_history(user_id: int, chat_history: list):
    """Saves a user's current chat history to their JSON file."""
    path = os.path.join(history_dir, f"history_{user_id}.json")
    with open(path, "w", encoding="utf-8") as f:
        serializable_history = [
            {'role': item.role, 'parts': [{'text': part.text} for part in item.parts]}
            for item in chat_history
        ]
        json.dump(serializable_history, f, ensure_ascii=False, indent=2)


# --- Command & Message Handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Greets the user and checks if an API key is needed."""
    user_id = update.effective_user.id
    await update.message.reply_text("Vanakkam! I'm your Gemini-powered ChatBot 🤖.")

    # --- UPDATED: Check if we need to ask for a key ---
    # The order of checking is: global key -> user's saved key
    user_api_key = GEMINI_API_KEY or load_api_key(user_id)
    
    # If the user is new AND we still don't have a key for them, ask for it.
    if user_id not in user_bots and not user_api_key:
        user_states[user_id] = 'awaiting_api_key'
        await update.message.reply_text(
            "To get started, I need a Google Gemini API key. "
            "You can get one from Google AI Studio.\n\n"
            "Please send me your API key. I'll save it for our future chats."
        )

async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /clear command to erase chat history."""
    user_id = update.effective_user.id
    save_history(user_id, [])
    if user_id in user_bots:
        bot_instance = user_bots[user_id]
        bot_instance.chat = bot_instance.model.start_chat(history=[])
    await update.message.reply_text("🧹 Poof! Your chat history has been cleared.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """The main handler for all text messages, including API key submission."""
    user_id = update.effective_user.id
    user_msg = update.message.text

    # --- STATE 1: Waiting for API Key ---
    if user_states.get(user_id) == 'awaiting_api_key':
        api_key = user_msg.strip()
        if not api_key.startswith("AIza") or len(api_key) < 35:
            await update.message.reply_text("That doesn't look like a valid Gemini API key. Please try again.")
            return

        # --- NEW: Save the validated key for the future ---
        save_api_key(user_id, api_key)
        
        bot_instance = ChatBot(model_name=chosen_model, api_key=api_key)
        loaded_history = load_history(user_id)
        if loaded_history:
            bot_instance.chat = bot_instance.model.start_chat(history=loaded_history)
        user_bots[user_id] = bot_instance
        
        del user_states[user_id]
        
        await update.message.reply_text("✅ Super! Your API key is saved. You can start chatting now.")
        return

    # --- STATE 2: Normal Chat ---
    if user_id not in user_bots:
        # --- UPDATED: Check for saved key before asking ---
        user_api_key = GEMINI_API_KEY or load_api_key(user_id)

        if not user_api_key:
            user_states[user_id] = 'awaiting_api_key'
            await update.message.reply_text(
                "I need a Google Gemini API key to work. Please send me your key to start chatting."
            )
            return
        else: # We found a key (either global or user's saved one)
            bot_instance = ChatBot(model_name=chosen_model, api_key=user_api_key)
            loaded_history = load_history(user_id)
            if loaded_history:
                bot_instance.chat = bot_instance.model.start_chat(history=loaded_history)
            user_bots[user_id] = bot_instance

    bot_instance = user_bots[user_id]
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action='typing')
    response_text = bot_instance.get_response(user_msg)
    save_history(user_id, bot_instance.chat.history)
    await update.message.reply_text(response_text)


# --- Main Execution Block ---
if __name__ == "__main__":
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 Telegram Bot is running and ready to chat...")
    app.run_polling()

