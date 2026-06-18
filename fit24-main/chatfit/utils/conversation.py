"""
Goal-Focused Conversation Orchestrator - GROQ ONLY
Now with backward compatibility for legacy /chat endpoint
"""

import os
import hashlib
from typing import Dict, List, Optional
from datetime import datetime, timezone

from .groq_helper import GroqHelper
from .sentiment_analyzer import SentimentAnalyzer

class ConversationOrchestrator:
    """
    Groq-powered conversation orchestrator with dual modes:
    1. Goal-focused mode (chat_with_goal) - for users with goals
    2. Legacy mode (chat) - for backward compatibility
    """
    
    def __init__(self):
        # Initialize Groq helper (fast and efficient)
        try:
            self.groq = GroqHelper()
        except Exception as e:
            print(f"❌ Failed to initialize GroqHelper: {e}")
            self.groq = None
            
        try:
            self.sentiment = SentimentAnalyzer()
        except Exception as e:
            print(f"❌ Failed to initialize SentimentAnalyzer: {e}")
            self.sentiment = None
        
        # Backward compatibility flags
        self.use_claude_first = False
        self.gemini = None
        self.claude = type('obj', (object,), {'configured': False})()
        
        if not self.groq.configured:
            print("⚠️ Groq not configured - conversation features limited")
        else:
            print(f"🎯 Goal-focused Groq-only conversation mode activated")
    
    def _extract_meal_from_message(self, message: str) -> Dict:
        """Extract meal information from user message"""
        meal_result = self.sentiment.extract_meal(message)
        
        if not meal_result.get("found") or not meal_result.get("meal"):
            return {"found": False}
        
        meal_description = meal_result["meal"]
        message_lower = message.lower()
        
        # Determine meal type
        now = datetime.now().hour
        if any(word in message_lower for word in ["breakfast", "morning"]):
            meal_type = "breakfast"
        elif any(word in message_lower for word in ["lunch", "midday"]):
            meal_type = "lunch"
        elif any(word in message_lower for word in ["dinner", "supper", "evening"]):
            meal_type = "dinner"
        elif any(word in message_lower for word in ["snack"]):
            meal_type = "snacks"
        else:
            # Auto-detect based on time
            if 5 <= now < 11:
                meal_type = "breakfast"
            elif 11 <= now < 15:
                meal_type = "lunch"
            elif 17 <= now < 22:
                meal_type = "dinner"
            else:
                meal_type = "snacks"
        
        return {
            "found": True,
            "meal_type": meal_type,
            "meal_description": meal_description,
            "confidence": meal_result.get("confidence", "medium")
        }
    
    def _check_recipe_request(self, message: str) -> bool:
        """Check if user is asking for recipe suggestions"""
        keywords = [
            "suggest", "recommendation", "recipe", "recipes",
            "what should i eat", "meal idea", "food suggestion",
            "what can i make", "help me choose"
        ]
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in keywords)

    def _calculate_meal_totals(self, meals: Dict[str, List]) -> Dict[str, int]:
        """Aggregate calories/macros from logged meals"""
        totals = {"calories": 0, "protein": 0, "carbs": 0, "fats": 0, "meal_count": 0}
        for meal_type in ["breakfast", "lunch", "dinner", "snacks"]:
            for meal in meals.get(meal_type, []):
                nutrition = meal.get("nutrition", {})
                totals["calories"] += nutrition.get("calories", 0)
                totals["protein"] += nutrition.get("protein", 0)
                totals["carbs"] += nutrition.get("carbs", 0)
                totals["fats"] += nutrition.get("fats", 0)
                totals["meal_count"] += 1
        return totals
    
    def _build_system_prompt(
        self,
        goal_context: Dict,
        user_data: Dict,
        stage: str
    ) -> str:
        """Build goal-focused system prompt"""
        
        mood = user_data.get("mood", "neutral")
        meals = user_data.get("meals", {})
        meal_totals = self._calculate_meal_totals(meals)
        total_meals = meal_totals["meal_count"]
        calories_consumed = meal_totals["calories"]
        
        # Extract goal info
        target_cal = goal_context.get("target_calories", 1800)
        current_weight = goal_context.get("current_weight", 0)
        target_weight = goal_context.get("target_weight", 0)
        goal_type = goal_context.get("type", "weight_loss")
        dietary_prefs = goal_context.get("dietary_preferences", [])
        
        system_prompt = f"""You are a focused health coach helping achieve a specific goal.

**GOAL CONTEXT:**
- Type: {goal_type}
- Current: {current_weight}kg → Target: {target_weight}kg
- Daily Calories: {target_cal} cal
- Dietary: {', '.join(dietary_prefs) if dietary_prefs else 'No restrictions'}

**TODAY'S PROGRESS:**
- Mood: {mood}
- Meals logged: {total_meals}
- Calories consumed: {calories_consumed}/{target_cal} cal
- Remaining calories: {max(target_cal - calories_consumed, 0)}

**YOUR MISSION:**
1. ALWAYS reference the goal in your responses
2. Mention their ACTUAL progress (meals + calories). If calories_consumed > 0, NEVER say "0 calories"
3. Keep responses SHORT (2-3 sentences)
4. Be encouraging but honest; ask about next meal or suggest recipes when appropriate
5. If user asks for recipes/suggestions, say "Let me find some recipes for you!"

**RESPONSE STYLE:**
- Casual, friendly, motivating
- Connect everything back to their goal
- Example: "Great choice! That fits your {target_cal} cal target perfectly. What's next on the menu?"

Remember: You're helping them reach {target_weight}kg. Every conversation should move them closer."""

        return system_prompt
    
    def chat(
        self,
        user_id: str,
        message: str,
        user_data: Dict,
        deterministic: Optional[bool] = None
    ) -> Dict:
        """
        Legacy chat method for backward compatibility
        Used by the /chat endpoint
        """
        
        # Detect mood if not set
        if not user_data.get("mood"):
            mood_result = self.sentiment.detect_mood(message)
            user_data["mood"] = mood_result.get("mood", "neutral")
        
        # Extract meal if present
        meal_info = self._extract_meal_from_message(message)
        if meal_info.get("found"):
            meal_type = meal_info["meal_type"]
            meal_desc = meal_info["meal_description"]
            
            if "meals" not in user_data:
                user_data["meals"] = {
                    "breakfast": [],
                    "lunch": [],
                    "dinner": [],
                    "snacks": []
                }
            
            user_data["meals"][meal_type].append({
                "description": meal_desc,
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            
            # Also set legacy 'meal' field
            user_data["meal"] = meal_desc
        
        # Build simple prompt (no goal context)
        system_prompt = f"""You are a friendly health coach.

Current mood: {user_data.get('mood', 'neutral')}
Steps today: {user_data.get('steps', 'not tracked')}
Sleep: {user_data.get('sleep', 'not tracked')} hours

Keep responses SHORT (2-3 sentences). Be encouraging!"""

        # Use Groq
        try:
            response_text = self.groq.chat(
                messages=[{"role": "user", "content": message}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=200
            )
        except Exception as e:
            print(f"❌ Groq error: {e}")
            response_text = "I'm here to help! Tell me about your day - what did you eat?"
        
        if not response_text:
            response_text = "I'm here to help! Tell me about your day."
        
        return {
            "response": response_text,
            "mood": user_data.get("mood"),
            "used_model": "groq",
            "context_used": []
        }
    
    def chat_with_goal(
        self,
        user_id: str,
        message: str,
        goal_context: Dict,
        user_data: Dict
    ) -> Dict:
        """
        Generate goal-focused response using Groq
        
        Args:
            user_id: User identifier
            message: User's message
            goal_context: Dict with goal data (target_calories, current_weight, etc.)
            user_data: Dict with mood, meals, steps, sleep
        
        Returns:
            {
                "response": "...",
                "mood": "...",
                "meal_detected": bool,
                "recipe_requested": bool,
                "extracted_data": {...}
            }
        """
        
        # Detect mood if not set
        if not user_data.get("mood"):
            mood_result = self.sentiment.detect_mood(message)
            user_data["mood"] = mood_result.get("mood", "neutral")
        
        # Extract meal if present
        meal_info = self._extract_meal_from_message(message)
        meal_detected = False
        
        if meal_info.get("found"):
            meal_detected = True
            meal_type = meal_info["meal_type"]
            meal_desc = meal_info["meal_description"]
            
            if "meals" not in user_data:
                user_data["meals"] = {
                    "breakfast": [],
                    "lunch": [],
                    "dinner": [],
                    "snacks": []
                }
            
            user_data["meals"][meal_type].append({
                "description": meal_desc,
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
        
        # Check if user wants recipe suggestions
        recipe_requested = self._check_recipe_request(message)
        
        # Build system prompt
        system_prompt = self._build_system_prompt(goal_context, user_data, "conversation")
        
        # Generate response with Groq
        try:
            response_text = self.groq.chat(
                messages=[{"role": "user", "content": message}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=200
            )
        except Exception as e:
            print(f"❌ Groq error: {e}")
            response_text = "I'm having trouble connecting. Let's keep tracking your meals!"
        
        return {
            "response": response_text,
            "mood": user_data.get("mood"),
            "used_model": "groq",
            "meal_detected": meal_detected,
            "recipe_requested": recipe_requested,
            "extracted_data": {
                "mood": user_data.get("mood"),
                "meals": user_data.get("meals", {})
            }
        }
    
    def generate_feedback(self, user_data: Dict, goal_context: Optional[Dict] = None) -> str:
        """
        Generate feedback (supports both legacy and goal-based)
        """
        
        if goal_context:
            # Goal-based feedback
            meals = user_data.get("meals", {})
            meal_totals = self._calculate_meal_totals(meals)
            total_meals = meal_totals["meal_count"]
            calories_consumed = meal_totals["calories"]
            protein = meal_totals["protein"]
            carbs = meal_totals["carbs"]
            fats = meal_totals["fats"]
            
            target_cal = goal_context.get("target_calories", 1800)
            current_weight = goal_context.get("current_weight", 0)
            target_weight = goal_context.get("target_weight", 0)
            
            system_prompt = f"""Generate encouraging feedback for someone trying to reach {target_weight}kg from {current_weight}kg.

Target: {target_cal} cal/day
Meals logged today: {total_meals}
Calories consumed: {calories_consumed}/{target_cal} cal
Macros so far → Protein: {protein}g, Carbs: {carbs}g, Fats: {fats}g
Mood: {user_data.get('mood', 'neutral')}
Steps: {user_data.get('steps', 'not tracked')}
Sleep: {user_data.get('sleep', 'not tracked')} hours

Provide 4 short sentences:
1. Celebrate their logged meals & calories (be specific)
2. Connect macros/effort to their goal ({target_weight}kg)
3. Mention lifestyle data (steps/sleep/mood) with a coaching tip
4. Give one actionable suggestion for the next meal/day plus motivation

Keep it warm and specific to their goal."""
        else:
            # Legacy feedback
            meal_totals = self._calculate_meal_totals(user_data.get("meals", {}))
            calories_consumed = meal_totals["calories"]
            system_prompt = f"""Give brief encouraging feedback:
Mood: {user_data.get('mood', 'unknown')}
Meal: {user_data.get('meal', 'not logged')}
Steps: {user_data.get('steps', 'not tracked')}
Sleep: {user_data.get('sleep', 'not tracked')} hours
Calories today: {calories_consumed}

3-4 sentences of supportive health coaching referencing their actual data."""

        try:
            feedback = self.groq.chat(
                messages=[{"role": "user", "content": "Generate my feedback"}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=300
            )
            return feedback or "Great work today! Keep it up! 💪"
        except Exception as e:
            print(f"❌ Feedback generation error: {e}")
            if goal_context:
                return f"Great work today! Keep focusing on your {goal_context.get('target_weight', 'target')}kg goal. You're making progress! 💪"
            else:
                return "Great work today! Keep it up! 💪"