import google.generativeai as genai
import os
from typing import List, Dict, Any
from PIL import Image

class GeminiHelper:
    """
    Wrapper for Google Gemini API interactions.
    Handles text generation, embeddings, and vision tasks.
    """
    
    def __init__(self, api_key: str = None):
        if api_key is None:
            api_key = (
                os.getenv("GOOGLE_API_KEY")
                or os.getenv("GEMINI_API_KEY")
                or "AIzaSyCPW56dvfOlFgms_8aJXEDNnH3wklnOql0"
            )
        
        genai.configure(api_key=api_key)
        
        # Chat + general generation model
        self.gen_model = genai.GenerativeModel("gemini-2.0-flash-exp")

        # Vision model (for meal image analysis)
        self.vision_model = genai.GenerativeModel("gemini-2.0-flash-exp")

        # Embedding model (FIXED: Added models/ prefix)
        self.embed_model = "models/text-embedding-004"

    def generate_feedback(self, user_data: Dict[str, Any]) -> str:
        """Generate personalized health feedback"""
        prompt = self._build_feedback_prompt(user_data)
        
        try:
            response = self.gen_model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            return f"Error generating feedback: {str(e)}. Default: Keep up the good work!"
    
    def _build_feedback_prompt(self, user_data: Dict[str, Any]) -> str:
        mood = user_data.get('mood', 'unknown')
        meals = user_data.get('meals', {})
        steps = user_data.get('steps', 'not tracked')
        sleep = user_data.get('sleep', 'not tracked')
        heart_rate = user_data.get('heart_rate', 'not tracked')
        
        # Build meal summary
        meal_summary = []
        for meal_type in ["breakfast", "lunch", "dinner", "snacks"]:
            entries = meals.get(meal_type, [])
            if entries:
                meal_list = [entry.get('description', 'Unknown') for entry in entries]
                meal_summary.append(f"{meal_type.title()}: {', '.join(meal_list)}")
        
        meal_text = "\n".join(meal_summary) if meal_summary else "No meals logged yet"
        
        prompt = f"""You are a compassionate health coach having a supportive conversation. The client is feeling {mood} today.

**USER DATA:**
- Mood: {mood}
- Meals logged today:
{meal_text}
- Steps: {steps}
- Sleep: {sleep} hours
- Heart Rate: {heart_rate} bpm

Provide short, meal-focused health feedback. Keep it warm, supportive and under 200 words.
Focus especially on their meals and nutrition.
"""
        return prompt

    def generate_embedding(self, text: str) -> List[float]:
        """Generate vector embedding for semantic search (768 dimensions)"""
        try:
            result = genai.embed_content(
                model=self.embed_model,
                content=text
            )

            emb = result.get("embedding")

            # Handle both Gemini API embedding formats:
            # New → {'embedding': {'values': [...]}}
            # Old → {'embedding': [...]}
            if isinstance(emb, dict) and "values" in emb:
                return emb["values"]
            
            return emb

        except Exception as e:
            print(f"❌ Embedding generation failed: {str(e)}")
            print(f"   Make sure model name has 'models/' prefix")
            # Return zero vector as fallback (768 dimensions for text-embedding-004)
            return [0.0] * 768
    
    def analyze_image(self, image_path: str, prompt: str = None) -> str:
        """Analyze food image and extract structured nutrition estimation"""

        if prompt is None:
            prompt = """You are a professional nutritionist analyzing this food image.

Provide a structured analysis in EXACTLY this format:

Meal: [name]
Ingredients: [comma separated]
Calories: [range like "400-500"]
Protein: [number]
Carbs: [number]
Fats: [number]
Portion: [small/medium/large]
"""

        try:
            print(f"📸 Analyzing image: {image_path}")

            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image file not found: {image_path}")

            img = Image.open(image_path)
            if img.mode != "RGB":
                img = img.convert("RGB")

            # Method 1: Upload file to Gemini
            try:
                uploaded_file = genai.upload_file(image_path)
                response = self.vision_model.generate_content([prompt, uploaded_file])
                genai.delete_file(uploaded_file.name)
                return response.text.strip()

            except:
                # Method 2: Send image object directly
                response = self.vision_model.generate_content([prompt, img])
                return response.text.strip()

        except Exception as e:
            return f"""Meal: Unable to analyze
Ingredients: Error
Calories: N/A
Protein: N/A
Carbs: N/A
Fats: N/A
Portion: N/A

Error: {str(e)}"""

    def chat_completion(self, messages: List[Dict[str, str]], system_prompt: str = None) -> str:
        """Generate chat completion from message history"""
        full_prompt = system_prompt + "\n\n" if system_prompt else ""
        for msg in messages:
            full_prompt += f"{msg['role'].title()}: {msg['content']}\n"
        full_prompt += "Assistant: "
        
        try:
            response = self.gen_model.generate_content(full_prompt)
            return response.text.strip()
        except Exception as e:
            return f"Chat error: {str(e)}"