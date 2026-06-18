# 💬 Mood-Based Food Recommendations - Usage Examples

## Example 1: Sad User with Good Calorie Budget

### User Message
```
"I'm feeling really sad today. Nothing seems to be going right. 
I had a terrible day at work and now I just feel alone."
```

### What Happens Behind the Scenes

1. **Mood Detection**: "sad" detected
2. **Food Mood Mapping**: sad → "sad" category
3. **Remaining Calories**: 480 cal available
4. **Condition Check**: sad ∈ negative_moods ✓ AND 480 > 150 ✓
5. **Food Retrieval**: Get 4 foods tagged with "sad" mood
6. **Filtering**: Keep foods ≤ 480 cal (all qualify)
7. **Selection**: Top 3 viable candidates

### Response

```json
{
  "success": true,
  "response": "I hear you - it sounds like today has been really tough. When we're feeling 
    down, sometimes a little comfort is exactly what we need. I've got some mood-boosting 
    snacks that might help. Dark chocolate, for example, has mood-lifting compounds. A warm 
    cup of chamomile tea could help you unwind. Or how about some comfort soup? You still 
    have plenty of calories to enjoy something nourishing today. Remember, rough days are 
    temporary - you're doing great by taking care of yourself.",
  
  "used_model": "groq",
  "meal_detected": false,
  
  "mood_food_suggestions": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440001",
      "title": "Dark Chocolate",
      "description": "Rich 70% dark chocolate with antioxidants and mood-boosting phenylethylamine",
      "calories": 170,
      "mood_tags": ["sad", "comfort", "energetic"],
      "tags": ["chocolate", "dessert", "snack"],
      "macros": {
        "protein": 3,
        "fat": 12,
        "carbs": 15
      }
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440002",
      "title": "Chamomile Tea with Honey",
      "description": "Calming herbal tea with natural sweetness - perfect for unwinding",
      "calories": 35,
      "mood_tags": ["sad", "calm", "comfort"],
      "tags": ["tea", "beverage", "herbal"],
      "macros": {
        "protein": 0,
        "fat": 0,
        "carbs": 9
      }
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440003",
      "title": "Comfort Chicken Soup",
      "description": "Warm, nourishing soup with vegetables - the ultimate comfort food",
      "calories": 150,
      "mood_tags": ["sad", "comfort", "nourishing"],
      "tags": ["soup", "chicken", "vegetable"],
      "macros": {
        "protein": 12,
        "fat": 3,
        "carbs": 18
      }
    }
  ],
  
  "daily_summary": {
    "consumed": 1520,
    "target": 2000,
    "remaining": 480,
    "meals_logged": 3
  },
  "recipe_suggestions": [...]
}
```

---

## Example 2: Stressed User - Low Calorie Budget

### User Message
```
"Work deadline stress is killing me. I need to get this project done by EOD.
My boss is breathing down my neck!"
```

### What Happens

1. **Mood Detection**: "stressed" detected
2. **Food Mood Mapping**: stressed → "stressed" category
3. **Remaining Calories**: 120 cal available
4. **Condition Check**: stressed ∈ negative_moods ✓ BUT 120 < 150 ✗
5. **Result**: NO mood food suggestions (budget too low)

### Response

```json
{
  "success": true,
  "response": "That's a lot of pressure you're handling! Deadlines can feel overwhelming. 
    Here's the thing - you're almost at your daily calorie goal, which is great! 
    Let's focus on managing stress through hydration and deep breathing for the next bit. 
    After dinner, if you want something small, we can revisit. For now, maybe take a 
    5-minute walk break - sometimes stepping away helps with focus. You've got this!",
  
  "used_model": "groq",
  "meal_detected": false,
  
  "mood_food_suggestions": null,  // Budget too low
  
  "daily_summary": {
    "consumed": 1880,
    "target": 2000,
    "remaining": 120,
    "meals_logged": 4
  }
}
```

---

## Example 3: Happy User - No Suggestions

### User Message
```
"Great news! I just got promoted at work! This is amazing! 
Celebrating with my team tonight!"
```

### What Happens

1. **Mood Detection**: "happy" detected
2. **Food Mood Mapping**: happy → "happy" category
3. **Remaining Calories**: 400 cal available
4. **Condition Check**: happy ∉ negative_moods ✗
5. **Result**: NO mood food suggestions (positive mood, not needed)

### Response

```json
{
  "success": true,
  "response": "That's AMAZING news! Congratulations on your promotion! You absolutely 
    deserve this - all your hard work has paid off! Celebrating with your team is perfect. 
    You still have 400 calories to enjoy something special tonight. Go celebrate! You've 
    earned it! This is such a great milestone. How are you feeling about the new role?",
  
  "used_model": "groq",
  "meal_detected": false,
  
  "mood_food_suggestions": null,  // Positive mood, no suggestion needed
  
  "daily_summary": {
    "consumed": 1600,
    "target": 2000,
    "remaining": 400,
    "meals_logged": 3
  }
}
```

---

## Example 4: Anxious User with Dietary Constraints

### Using the Standalone `/mood-food/suggest` Endpoint

```bash
curl -X POST "http://localhost:8000/mood-food/suggest" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user456",
    "mood": "anxious",
    "message": "I have a big presentation tomorrow. My anxiety is through the roof.",
    "constraints": {
      "vegetarian": true,
      "allergies": ["nuts", "shellfish"],
      "max_cal": 200
    }
  }'
```

### Response

```json
{
  "success": true,
  "food_mood": "anxious",
  "suggestions": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440004",
      "title": "Banana with Peanut Butter",
      "description": "... but FILTERED OUT due to nut allergy",
      "calories": 190
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440005",
      "title": "Warm Milk with Honey",
      "description": "Calming dairy drink with natural sweetness - great for anxiety",
      "calories": 95,
      "mood_tags": ["anxious", "calm", "soothing"],
      "tags": ["milk", "honey", "beverage"],
      "macros": {
        "protein": 8,
        "fat": 2,
        "carbs": 12
      }
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440006",
      "title": "Greek Yogurt with Berries",
      "description": "Protein-rich yogurt with antioxidant berries - stabilizes mood",
      "calories": 150,
      "mood_tags": ["anxious", "calm", "healthy"],
      "tags": ["yogurt", "berries", "snack"],
      "macros": {
        "protein": 15,
        "fat": 1,
        "carbs": 18
      }
    }
  ],
  "message": "Found 2 anxiety-soothing foods matching your constraints"
}
```

---

## Example 5: Bored User - Weekend Vibe

### User Message
```
"It's a lazy Saturday. I've been sitting around all day feeling kinda blah.
Need some energy boost without going too crazy with calories."
```

### What Happens

1. **Mood Detection**: "bored" detected
2. **Food Mood Mapping**: bored → "bored" category
3. **Remaining Calories**: 250 cal available
4. **Condition Check**: bored ∈ negative_moods ✓ AND 250 > 150 ✓
5. **Food Retrieval**: Get 4 foods tagged with "bored" mood
6. **Filtering**: Keep foods ≤ 250 cal
7. **Selection**: Top 3 viable candidates

### Response

```json
{
  "success": true,
  "response": "Saturday blahs are real! Sometimes we just need a little pick-me-up 
    to shake off that blah feeling. Here's the thing - you can totally use some of your 
    remaining calories (250!) to get a little energy back. A quick healthy snack can 
    genuinely help with mood and energy. How about something crunchy? Or maybe a 
    smoothie? Sometimes the ritual of preparing something tasty can shift the whole vibe. 
    What sounds good to you?",
  
  "used_model": "groq",
  "meal_detected": false,
  
  "mood_food_suggestions": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440007",
      "title": "Energy Smoothie Bowl",
      "description": "Açai bowl with granola, berries, and coconut - energizing and delicious",
      "calories": 220,
      "mood_tags": ["bored", "energetic", "fun"],
      "tags": ["smoothie", "bowl", "breakfast"],
      "macros": {
        "protein": 8,
        "fat": 6,
        "carbs": 38
      }
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440008",
      "title": "Apple with Almond Butter",
      "description": "Crispy apple with creamy almond butter - natural energy boost",
      "calories": 195,
      "mood_tags": ["bored", "energetic", "snack"],
      "tags": ["apple", "nut-butter", "fruit"],
      "macros": {
        "protein": 7,
        "fat": 9,
        "carbs": 25
      }
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440009",
      "title": "Popcorn with Nutritional Yeast",
      "description": "Fun, crunchy snack with savory flavor - surprisingly satisfying",
      "calories": 120,
      "mood_tags": ["bored", "fun", "satisfying"],
      "tags": ["popcorn", "snack", "savory"],
      "macros": {
        "protein": 4,
        "fat": 3,
        "carbs": 18
      }
    }
  ],
  
  "daily_summary": {
    "consumed": 1750,
    "target": 2000,
    "remaining": 250,
    "meals_logged": 3
  }
}
```

---

## Example 6: Error Handling - No Foods Available

### User Message
```
"I'm really sad right now and I only have 50 calories left today."
```

### What Happens

1. **Mood Detection**: "sad" detected ✓
2. **Food Mood Mapping**: sad → "sad" category ✓
3. **Remaining Calories**: 50 cal available
4. **Condition Check**: sad ∈ negative_moods ✓ BUT 50 < 150 ✗
5. **Result**: NO suggestions (not enough calories even for smallest food)

### Response

```json
{
  "success": true,
  "response": "I can tell you're going through something difficult right now. 
    You're at your daily calorie goal, which is awesome - you've been taking great care 
    of yourself today! Tonight, let's focus on emotional support instead of food. 
    Maybe journaling, a hot bath, or calling a friend? Sometimes the best comfort 
    comes from connection, not calories. You're doing great. Sleep well tonight.",
  
  "used_model": "groq",
  "meal_detected": false,
  
  "mood_food_suggestions": null,  // No budget for suggestions
  
  "daily_summary": {
    "consumed": 1950,
    "target": 2000,
    "remaining": 50,
    "meals_logged": 4
  }
}
```

---

## Key Insights from Examples

### ✅ When Suggestions ARE Given
- User experiencing negative mood (sad, stressed, anxious, bored)
- Remaining calories > 150
- At least one mood-appropriate food fits budget
- AI naturally incorporates suggestion into coaching

### ✅ When Suggestions ARE NOT Given
- User in positive mood (happy, energetic)
- Remaining calories ≤ 150
- No mood foods match calorie budget
- AI provides emotional support instead of food focus

### ✅ Graceful Degradation
- System ALWAYS returns 200 OK
- ALWAYS provides coaching response
- Suggestions are OPTIONAL enhancement
- Never crashes or fails the main request

---

## Integration Tips for Frontend

### Display Patterns

**Option 1: Inline Card**
```
┌─────────────────────────────────┐
│ 🍫 Mood-Boosting Snack Ideas   │
├─────────────────────────────────┤
│ Dark Chocolate (170 cal)        │
│ Herbal Tea (35 cal)             │
│ Comfort Soup (150 cal)          │
└─────────────────────────────────┘
```

**Option 2: Suggestion Chip**
```
Coach: "I've found 3 mood-boosting foods that fit your budget!"
[Dark Chocolate] [Herbal Tea] [Comfort Soup]
```

**Option 3: Rich Card with Details**
```
Coach: "Here's what might help with that sad feeling..."

┌──────────────────────────────────────┐
│ 🍫 Dark Chocolate                    │
│ 170 calories | Comfort + Energetic   │
│ Rich 70% dark chocolate with         │
│ mood-boosting phenylethylamine       │
│ [ADD TO MEAL LOG]                    │
└──────────────────────────────────────┘
```

### Handling Null Response
```javascript
if (response.mood_food_suggestions === null) {
  // Don't show suggestions card
  // Just display the coaching message
} else if (response.mood_food_suggestions.length > 0) {
  // Show suggestions card with foods
  renderSuggestionsCard(response.mood_food_suggestions);
}
```

---

## Testing Mood Detection

Try these phrases to see how different moods are detected:

```
Sad: "I'm feeling down", "I'm so sad", "Nothing matters", "I feel terrible"
Stressed: "I'm stressed out", "Overwhelmed", "Deadline pressure", "So much pressure"
Anxious: "I'm nervous", "I'm anxious", "Worried about...", "Can't stop worrying"
Bored: "So bored", "Nothing to do", "Blah", "Feeling blah today"
Happy: "Excited!", "Great news!", "Amazing!", "I'm so happy!"
Calm: "Feeling peaceful", "All good", "Relaxed", "Everything's fine"
```

---

**Last Updated**: Implementation Complete
