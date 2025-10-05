# main.py
"""
Entry point for the CLI chatbot.

Usage:
    python main.py

What it does:
- Creates ModelManager to let user pick or use default model
- Instantiates ChatBot with chosen model
- Runs the CLI loop
"""

from bot.model_manager import ModelManager
from bot.chat_bot import ChatBot
from pyfiglet import figlet_format
from rich.console import Console
from rich.text import Text

console = Console()

# Create ASCII banner
ascii_banner = figlet_format("ChatBot", font="slant")

# Add "by Karthi" at bottom-right
lines = ascii_banner.split("\n")
max_width = max(len(line) for line in lines)

# Append "by Karthi" to second-to-last line for nice spacing
lines[-2] += " " * (max_width - len(lines[-2]) + 4) + "by Karthi"

# Convert back to single string
final_banner = "\n".join(lines)

def main():
    # Create model manager (reads .env for MODEL if present)
    mm = ModelManager()

    # Let user choose interactively (or keep default from .env)
    chosen_model = mm.select_model_interactive()

    # Create and run the chatbot CLI
    bot = ChatBot(model_name=chosen_model)
    bot.run()

if __name__ == "__main__":
    # Print banner in bold green
    console.print(final_banner, style="bold green")
    main()
