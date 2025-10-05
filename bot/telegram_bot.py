"""
ChatBot class: A streamlined 'brain' for an external application like a Telegram bot.
It manages the conversation history and interaction with the Google Generative AI API.
"""
import google.generativeai as genai

class ChatBot:
    """
    A wrapper around the Gemini model to handle chat sessions.
    
    Args:
        model_name (str): The name of the Gemini model to use.
        api_key (str): The Google AI API key. This allows the main script to pass the key securely.
    """
    # --- THIS IS THE FIX! ---
    # We've added 'api_key: str' so the Employee knows to accept the ID card from the Manager.
    def __init__(self, model_name: str, api_key: str):
        """
        Initializes the ChatBot.
        This __init__ method is now correct and accepts the 'api_key'.
        """
        self.model_name = model_name
        
        # Configure the SDK with the provided API key
        genai.configure(api_key=api_key)
        
        # Initialize the generative model
        self.model = genai.GenerativeModel(self.model_name)
        
        # Start a new, empty chat session. 
        # The main telegram_bot.py will load history into this.
        self.chat = self.model.start_chat(history=[])
    # --- END OF FIX ---

    def get_response(self, user_input: str) -> str:
        """
        Sends user_input to the AI model via the ongoing chat session 
        and returns the response text. This is the only function the Telegram bot needs to call.
        """
        try:
            # Send the message to the ongoing chat session
            response = self.chat.send_message(user_input)
            return response.text
        except Exception as e:
            # Provide a clear error message if the API call fails
            print(f"Error during API call: {e}")
            return f"⚠️ Apologies, an error occurred while talking to the AI: {e}"

