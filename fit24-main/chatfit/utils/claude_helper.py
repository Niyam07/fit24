"""
Claude API Helper
Handles conversation with Anthropic's Claude API
"""

import os
import anthropic
from typing import List, Dict, Optional
import time

class ClaudeHelper:
    """Wrapper for Anthropic Claude API"""
    
    def __init__(self, api_key: Optional[str] = None):
        if api_key is None:
            api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("CLAUDE_API_KEY")
        
        if not api_key:
            print("⚠️ Claude API key not configured")
            self.configured = False
            return
        
        try:
            self.client = anthropic.Anthropic(api_key=api_key)
            self.configured = True
            print("✅ Claude API configured")
        except Exception as e:
            print(f"❌ Claude initialization error: {str(e)}")
            self.configured = False
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        model: str = "claude-sonnet-4-20250514"
    ) -> Optional[str]:
        """
        Send messages to Claude and get response
        
        Args:
            messages: List of {"role": "user"|"assistant", "content": "..."}
            system_prompt: Optional system message
            temperature: 0.0-1.0, higher = more creative
            max_tokens: Max response length
            model: Claude model to use
        
        Returns:
            Assistant's response text or None if error
        """
        if not self.configured:
            return None
        
        try:
            # Convert messages to Claude format
            claude_messages = []
            for msg in messages:
                role = msg["role"]
                if role == "ai":
                    role = "assistant"
                claude_messages.append({
                    "role": role,
                    "content": msg["content"]
                })
            
            # Build request params
            request_params = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": claude_messages
            }
            
            if system_prompt:
                request_params["system"] = system_prompt
            
            # Call API
            response = self.client.messages.create(**request_params)
            
            # Extract text from response
            if response.content and len(response.content) > 0:
                return response.content[0].text
            
            return None
        
        except anthropic.APIError as e:
            print(f"❌ Claude API error: {str(e)}")
            return None
        except Exception as e:
            print(f"❌ Claude unexpected error: {str(e)}")
            return None
    
    def chat_streaming(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        model: str = "claude-sonnet-4-20250514"
    ):
        """
        Stream response from Claude (for real-time UI updates)
        
        Yields:
            Text chunks as they arrive
        """
        if not self.configured:
            yield None
            return
        
        try:
            # Convert messages
            claude_messages = []
            for msg in messages:
                role = msg["role"]
                if role == "ai":
                    role = "assistant"
                claude_messages.append({
                    "role": role,
                    "content": msg["content"]
                })
            
            # Build request
            request_params = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": claude_messages
            }
            
            if system_prompt:
                request_params["system"] = system_prompt
            
            # Stream response
            with self.client.messages.stream(**request_params) as stream:
                for text in stream.text_stream:
                    yield text
        
        except anthropic.APIError as e:
            print(f"❌ Claude streaming error: {str(e)}")
            yield None
        except Exception as e:
            print(f"❌ Claude streaming unexpected error: {str(e)}")
            yield None
    
    def generate_embedding_proxy(self, text: str) -> Optional[List[float]]:
        """
        Claude doesn't have embeddings API - this is a proxy method
        Returns None to signal caller should use Gemini embeddings
        """
        return None
