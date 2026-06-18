# utils/groq_helper.py
"""
Groq Helper - Lightning Fast Open Source LLM
Uses Llama 3.3 70B for quick, cost-effective conversations
"""

import os
from typing import List, Dict, Optional

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    print("⚠️ Groq not installed. Run: pip install groq")


class GroqHelper:
    """
    Wrapper for Groq API (hosts Llama 3.3, Mixtral, and other open source models)
    
    Benefits:
    - FREE tier available
    - Very fast inference (~300 tokens/sec)
    - Open source models (Llama 3.3, Mixtral)
    - Good quality for conversations
    """
    
    def __init__(self, api_key: Optional[str] = None, model: str = "llama-3.3-70b-versatile"):
        if api_key is None:
            api_key = os.getenv("GROQ_API_KEY")
        
        if not api_key or not GROQ_AVAILABLE:
            print("⚠️ Groq API key not configured")
            self.configured = False
            return
        
        # Skip Groq initialization if there are SSL issues
        try:
            self.client = Groq(api_key=api_key)
            self.model = model
            self.configured = True
            print(f"✅ Groq configured with {model}")
        except Exception as e:
            error_msg = str(e).lower()
            if "ssl" in error_msg or "context" in error_msg or "cert" in error_msg:
                print(f"⚠️ Groq SSL configuration issue, disabling Groq: {str(e)}")
                self.configured = False
                self.client = None
            else:
                print(f"❌ Groq initialization error: {str(e)}")
                print("   Disabling Groq due to configuration error")
                self.configured = False
                self.client = None
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024
    ) -> Optional[str]:
        """
        Send messages to Groq and get response
        
        Args:
            messages: List of {"role": "user"|"assistant", "content": "..."}
            system_prompt: Optional system message
            temperature: 0.0-1.0, higher = more creative
            max_tokens: Max response length
        
        Returns:
            Assistant's response text or None if error
        """
        if not self.configured:
            return None
        
        try:
            # Convert messages to Groq format
            groq_messages = []
            
            if system_prompt:
                groq_messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            
            for msg in messages:
                role = msg["role"]
                if role in ["ai", "assistant"]:
                    role = "assistant"
                elif role == "human":
                    role = "user"
                
                groq_messages.append({
                    "role": role,
                    "content": msg["content"]
                })
            
            # Call Groq API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=groq_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=1,
                stream=False
            )
            
            if response.choices and len(response.choices) > 0:
                return response.choices[0].message.content
            
            return None
        
        except Exception as e:
            print(f"❌ Groq API error: {str(e)}")
            
            error_str = str(e).lower()
            if "rate limit" in error_str or "429" in error_str:
                print("⚠️ Groq rate limit hit - using fallback")
            elif "model_decommissioned" in error_str or "400" in error_str:
                print(f"⚠️ Model {self.model} is deprecated. Try: llama-3.3-70b-versatile")
            
            return None
    
    def get_available_models(self) -> List[str]:
        """Get list of available models"""
        if not self.configured:
            return []
        
        try:
            models = self.client.models.list()
            return [model.id for model in models.data]
        except Exception as e:
            print(f"Failed to get models: {str(e)}")
            return []
    
    def list_current_models(self) -> Dict[str, str]:
        """
        Returns currently supported Groq models (as of Dec 2024)
        """
        return {
            "llama-3.3-70b-versatile": "Latest Llama 3.3 - Best quality (70B)",
            "llama-3.1-8b-instant": "Fast Llama 3.1 - Quick responses (8B)",
            "llama-3.2-1b-preview": "Smallest Llama - Ultra fast (1B)",
            "llama-3.2-3b-preview": "Small Llama - Balanced (3B)",
            "mixtral-8x7b-32768": "Mixtral - Long context (32k tokens)",
            "gemma2-9b-it": "Google's Gemma 2 - Alternative (9B)",
        }