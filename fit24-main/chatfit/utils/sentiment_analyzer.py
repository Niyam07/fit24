import os
import re
from typing import Optional

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    print("⚠️ Groq not installed. Run: pip install groq")


class SentimentAnalyzer:
    """Enhanced mood/sentiment analyzer with Groq (Llama) for natural language understanding"""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "llama-3.3-70b-versatile"):
        """
        Initialize with Groq API
        
        Args:
            api_key: Groq API key (defaults to GROQ_API_KEY env var)
            model: Model to use (default: llama-3.3-70b-versatile)
                   Options: llama-3.3-70b-versatile, llama-3.1-8b-instant, 
                           mixtral-8x7b-32768, gemma2-9b-it
        """
        if api_key is None:
            api_key = os.getenv("GROQ_API_KEY")
        
        if not api_key or not GROQ_AVAILABLE:
            print("⚠️ Groq API key not configured - AI fallback disabled")
            self.configured = False
            self.client = None
            self.model = None
        else:
            try:
                self.client = Groq(api_key=api_key)
                self.model = model
                self.configured = True
                print(f"✅ SentimentAnalyzer configured with Groq ({model})")
            except Exception as e:
                error_msg = str(e).lower()
                if "ssl" in error_msg or "context" in error_msg or "cert" in error_msg:
                    print(f"⚠️ SentimentAnalyzer SSL configuration issue, disabling: {str(e)}")
                    self.configured = False
                    self.client = None
                else:
                    print(f"❌ Groq initialization error: {str(e)}")
                    print("   Disabling sentiment analysis due to configuration error")
                    self.configured = False
                    self.client = None
    
    def map_to_food_mood(self, mood: str) -> str:
        """
        Map raw mood (e.g. energetic, tired, stressed, calm, happy, sad, neutral)
        into one of: ["happy", "sad", "stressed", "angry", "bored", "anxious", "neutral"].
        
        This standardized set is used for food recommendations.
        
        Args:
            mood: Raw mood string from detect_mood()
        
        Returns:
            Mapped food mood string, defaults to "neutral" on error
        """
        try:
            mood_lower = str(mood).lower().strip()
            
            # Mapping from raw mood to food recommendation mood
            food_mood_map = {
                # Positive/Energetic moods -> happy
                'energetic': 'happy',
                'happy': 'happy',
                'joyful': 'happy',
                'pleased': 'happy',
                'excited': 'happy',
                'motivated': 'happy',
                'positive': 'happy',
                'great': 'happy',
                'awesome': 'happy',
                'fantastic': 'happy',
                'blessed': 'happy',
                'grateful': 'happy',
                
                # Tired/Bored moods -> bored
                'tired': 'bored',
                'exhausted': 'bored',
                'sleepy': 'bored',
                'sluggish': 'bored',
                'low': 'bored',
                'drained': 'bored',
                
                # Calm moods -> neutral/calm behavior
                'calm': 'neutral',
                'relaxed': 'neutral',
                'peaceful': 'neutral',
                'chill': 'neutral',
                'zen': 'neutral',
                
                # Stressed/Anxious moods -> stressed or anxious
                'stressed': 'stressed',
                'anxious': 'anxious',
                'nervous': 'anxious',
                'worried': 'anxious',
                'panic': 'anxious',
                'overwhelmed': 'stressed',
                'tense': 'stressed',
                'pressure': 'stressed',
                'frazzled': 'stressed',
                'burnout': 'stressed',
                'burnt': 'stressed',
                
                # Sad/Down moods -> sad or angry
                'sad': 'sad',
                'down': 'sad',
                'depressed': 'sad',
                'blue': 'sad',
                'unhappy': 'sad',
                'miserable': 'sad',
                'upset': 'angry',
                'angry': 'angry',
                'frustrated': 'angry',
                'irritated': 'angry',
                'disappointed': 'sad',
                'discouraged': 'sad',
                'gloomy': 'sad',
                
                # Default fallback
                'neutral': 'neutral',
                'unknown': 'neutral',
            }
            
            # Return mapped mood or default to neutral
            return food_mood_map.get(mood_lower, 'neutral')
        
        except Exception as e:
            # Graceful fallback on any error
            print(f"⚠️ Food mood mapping error: {str(e)}")
            return 'neutral'
    
    def detect_mood(self, text: str) -> dict:
        """
        Enhanced mood detection with more natural language patterns
        
        Returns:
            dict with mood, confidence, and explanation
        """
        text_lower = text.lower()
        
        # Enhanced keyword patterns with context
        mood_patterns = {
            'energetic': {
                'keywords': ['energetic', 'pumped', 'great', 'awesome', 'amazing', 'fantastic', 
                            'motivated', 'active', 'ready', 'excited', 'hyped', 'fired up',
                            'feel good', 'feeling good', 'on top', 'crushing it'],
                'phrases': ['feeling great', 'feeling awesome', 'full of energy', 'ready to go',
                           'lets go', "let's go", 'pumped up', 'feeling motivated']
            },
            'happy': {
                'keywords': ['happy', 'joyful', 'glad', 'pleased', 'cheerful', 'delighted', 
                            'content', 'satisfied', 'positive', 'good mood', 'wonderful',
                            'blessed', 'grateful', 'thankful'],
                'phrases': ['feeling happy', 'in a good mood', 'pretty good', 'doing well',
                           'feeling blessed', 'feeling grateful', 'life is good']
            },
            'tired': {
                'keywords': ['tired', 'exhausted', 'sleepy', 'fatigue', 'drained', 'worn out', 
                            'sluggish', 'weary', 'beat', 'wiped', 'spent', 'low energy',
                            'need sleep', 'need rest', 'cant keep', "can't keep", 'barely'],
                'phrases': ['feeling tired', 'so tired', 'really tired', 'very tired', 
                           'need coffee', 'need a nap', 'low on energy', 'running on empty',
                           'could use sleep', 'didnt sleep', "didn't sleep"]
            },
            'stressed': {
                'keywords': ['stressed', 'anxious', 'worried', 'nervous', 'overwhelmed', 'tense', 
                            'pressure', 'anxiety', 'panic', 'frazzled', 'burnt out', 'burnout',
                            'too much', 'swamped', 'hectic', 'crazy', 'intense'],
                'phrases': ['feeling stressed', 'so stressed', 'under pressure', 'too much going on',
                           'cant handle', "can't handle", 'feeling overwhelmed', 'stressed out',
                           'burnt out', 'burning out', 'at my limit']
            },
            'calm': {
                'keywords': ['calm', 'relaxed', 'peaceful', 'chill', 'zen', 'tranquil', 'serene',
                            'composed', 'mellow', 'easy', 'comfortable', 'centered', 'balanced',
                            'steady', 'cool'],
                'phrases': ['feeling calm', 'pretty relaxed', 'feeling peaceful', 'chilling',
                           'taking it easy', 'nice and calm', 'feeling zen', 'at peace']
            },
            'sad': {
                'keywords': ['sad', 'down', 'depressed', 'blue', 'unhappy', 'low', 'miserable', 
                            'upset', 'disappointed', 'discouraged', 'gloomy', 'melancholy',
                            'bummed', 'not great', 'rough', 'tough', 'hard'],
                'phrases': ['feeling sad', 'feeling down', 'not feeling great', 'bit down',
                           'pretty sad', 'having a rough', 'tough day', 'hard time',
                           'not doing well', 'feeling blue', 'feeling low']
            }
        }
        
        # Check for phrases first (more specific)
        for mood, patterns in mood_patterns.items():
            for phrase in patterns['phrases']:
                if phrase in text_lower:
                    return {
                        'mood': mood,
                        'confidence': 'high',
                        'method': 'phrase_match',
                        'detected_phrase': phrase,
                        'food_mood': self.map_to_food_mood(mood)
                    }
        
        # Then check keywords
        for mood, patterns in mood_patterns.items():
            for keyword in patterns['keywords']:
                if keyword in text_lower:
                    return {
                        'mood': mood,
                        'confidence': 'high',
                        'method': 'keyword',
                        'detected_word': keyword,
                        'food_mood': self.map_to_food_mood(mood)
                    }
        
        # Check for casual expressions
        casual_patterns = {
            'happy': ['im good', "i'm good", 'doing good', 'pretty good', 'all good', 
                     'great day', 'good day', 'nice day', ':)', '😊', '😃', '😄'],
            'tired': ['need sleep', 'so sleepy', 'cant wake', "can't wake", 'barely awake',
                     '😴', '😪', '🥱'],
            'energetic': ['lets do this', "let's do this", 'bring it', 'ready', '💪', '🔥', '⚡'],
            'stressed': ['so much', 'too busy', 'crazy day', 'insane', '😰', '😓', '😩'],
            'sad': ['not good', 'rough day', 'bad day', 'tough', '😢', '😞', '☹️'],
            'calm': ['all good', 'pretty chill', 'relaxing', 'easy day', '😌', '🧘']
        }
        
        for mood, expressions in casual_patterns.items():
            for expr in expressions:
                if expr in text_lower:
                    return {
                        'mood': mood,
                        'confidence': 'medium',
                        'method': 'casual_expression',
                        'detected_expression': expr,
                        'food_mood': self.map_to_food_mood(mood)
                    }
        
        # If no patterns matched, use AI (Groq)
        if not self.configured:
            return {
                'mood': 'neutral',
                'confidence': 'low',
                'method': 'fallback',
                'reason': 'groq_not_configured',
                'food_mood': 'neutral'
            }
        
        try:
            prompt = """Analyze the mood/emotion in this message in a conversational context.

Message: "{text}"

The person is casually chatting with a health coach. What mood are they expressing?

Respond ONLY with one word from: energetic, tired, stressed, calm, happy, sad, neutral

Mood:"""

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a mood detection assistant. Respond only with one word: energetic, tired, stressed, calm, happy, sad, or neutral."},
                    {"role": "user", "content": prompt.format(text=text)}
                ],
                temperature=0.3,
                max_tokens=10
            )
            
            mood_text = response.choices[0].message.content.strip().lower()
            
            # Extract just the mood word
            mood_words = ['energetic', 'tired', 'stressed', 'calm', 'happy', 'sad', 'neutral']
            detected_mood = 'neutral'
            for word in mood_words:
                if word in mood_text:
                    detected_mood = word
                    break
            
            return {
                'mood': detected_mood,
                'confidence': 'medium',
                'method': 'ai_analysis',
                'raw_response': mood_text,
                'food_mood': self.map_to_food_mood(detected_mood)
            }
        
        except Exception as e:
            print(f"AI mood detection error: {str(e)}")
            return {
                'mood': 'neutral',
                'confidence': 'low',
                'method': 'fallback',
                'error': str(e),
                'food_mood': 'neutral'
            }
    
    def extract_meal(self, text: str) -> dict:
        """
        Enhanced meal extraction with better natural language understanding
        """
        text_lower = text.lower()
        
        # Food indicators - more comprehensive
        food_indicators = [
            # Verbs
            'ate', 'eat', 'eating', 'had', 'have', 'having', 'grabbed', 'got',
            'ordered', 'made', 'cooked', 'prepared', 'tried', 'finished',
            'munched', 'snacked', 'drank', 'drinking', 'consumed',
            # Nouns
            'meal', 'breakfast', 'lunch', 'dinner', 'snack', 'food',
            'brunch', 'supper', 'bite', 'dish', 'plate',
            # Common foods (quick detection)
            'pizza', 'burger', 'salad', 'chicken', 'pasta', 'sandwich',
            'rice', 'noodles', 'soup', 'steak', 'fish', 'sushi',
            'tacos', 'burrito', 'curry', 'ramen', 'poke', 'bowl'
        ]
        
        # Check for food mentions
        has_food_mention = any(indicator in text_lower for indicator in food_indicators)
        
        if not has_food_mention:
            # Quick check for food emojis
            food_emojis = ['🍕', '🍔', '🥗', '🍗', '🍜', '🍣', '🌮', '🍝', '🍱', '🥙', '🍲', '🥘']
            if any(emoji in text for emoji in food_emojis):
                has_food_mention = True
        
        if not has_food_mention:
            return {
                'meal': None,
                'found': False,
                'reason': 'no_food_indicators'
            }
        
        # Use AI (Groq) to extract meal details
        if not self.configured:
            # Fallback: try simple regex extraction
            words = text_lower.split()
            for i, word in enumerate(words):
                if word in ['ate', 'had', 'ordered', 'got', 'made']:
                    # Get next 1-5 words as potential food
                    potential_food = ' '.join(words[i+1:min(i+6, len(words))])
                    if len(potential_food) > 2:
                        return {
                            'meal': potential_food,
                            'found': True,
                            'confidence': 'low',
                            'method': 'fallback_regex'
                        }
            return {
                'meal': None,
                'found': False,
                'reason': 'groq_not_configured'
            }
        
        try:
            prompt = """Extract the food/meal description from this message.

Message: "{text}"

Rules:
- List ONLY the food items mentioned (e.g., "large pepperoni pizza" or "chicken caesar salad and iced tea")
- Include portion/size if mentioned (large, small, medium)
- Keep it natural and concise (under 50 words)
- If no specific food mentioned, respond with: "none"
- Don't add extra commentary

Food items:"""

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a meal extraction assistant. Extract only the food items mentioned, or respond with 'none' if no food is mentioned."},
                    {"role": "user", "content": prompt.format(text=text)}
                ],
                temperature=0.3,
                max_tokens=100
            )
            
            meal_text = response.choices[0].message.content.strip()
            
            # Clean up response
            meal_text = meal_text.replace('Food items:', '').strip()
            meal_text = meal_text.replace('Food:', '').strip()
            
            # Check if valid meal
            if meal_text.lower() in ['none', 'no food', 'not mentioned', 'n/a', 'nothing']:
                return {
                    'meal': None,
                    'found': False,
                    'reason': 'ai_found_nothing'
                }
            
            # Quick validation - must have at least one food word
            common_foods = ['pizza', 'burger', 'salad', 'chicken', 'rice', 'pasta', 'sandwich',
                          'eggs', 'oatmeal', 'yogurt', 'fruit', 'vegetables', 'meat', 'fish',
                          'bread', 'cheese', 'milk', 'coffee', 'tea', 'juice', 'smoothie',
                          'cereal', 'toast', 'bagel', 'wrap', 'bowl', 'plate', 'meal']
            
            has_food_word = any(food in meal_text.lower() for food in common_foods)
            
            if not has_food_word and len(meal_text.split()) < 2:
                return {
                    'meal': None,
                    'found': False,
                    'reason': 'invalid_extraction'
                }
            
            return {
                'meal': meal_text,
                'found': True,
                'confidence': 'high',
                'method': 'ai_extraction'
            }
        
        except Exception as e:
            print(f"Meal extraction error: {str(e)}")
            
            # Fallback: try simple regex extraction
            words = text_lower.split()
            for i, word in enumerate(words):
                if word in ['ate', 'had', 'ordered', 'got', 'made']:
                    # Get next 1-5 words as potential food
                    potential_food = ' '.join(words[i+1:min(i+6, len(words))])
                    if len(potential_food) > 2:
                        return {
                            'meal': potential_food,
                            'found': True,
                            'confidence': 'low',
                            'method': 'fallback_regex'
                        }
            
            return {
                'meal': None,
                'found': False,
                'error': str(e)
            }
    
    def analyze_message_intent(self, text: str) -> dict:
        """
        Analyze what the user is trying to communicate
        Useful for better conversation flow
        """
        text_lower = text.lower()
        
        intents = {
            'greeting': ['hi', 'hello', 'hey', 'good morning', 'good afternoon', 'whats up', "what's up"],
            'question': ['?', 'what', 'how', 'why', 'when', 'where', 'can you', 'could you'],
            'sharing_info': ['i am', "i'm", 'i feel', 'i ate', 'i had', 'i did', 'today i'],
            'request_help': ['help', 'need', 'want', 'can you help', 'advice', 'suggest'],
            'affirmation': ['yes', 'yeah', 'yep', 'sure', 'ok', 'okay', 'alright', 'correct'],
            'negation': ['no', 'nope', 'not', 'dont', "don't", 'didnt', "didn't"],
        }
        
        detected_intents = []
        for intent, patterns in intents.items():
            if any(pattern in text_lower for pattern in patterns):
                detected_intents.append(intent)
        
        return {
            'intents': detected_intents if detected_intents else ['unknown'],
            'is_question': '?' in text or any(q in text_lower for q in ['what', 'how', 'why', 'when']),
            'is_greeting': any(g in text_lower for g in ['hi', 'hello', 'hey']),
            'is_sharing': any(s in text_lower for s in ["i'm", 'i am', 'i feel', 'i ate', 'i had'])
        }