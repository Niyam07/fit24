// frontend/src/components/GoalBasedChat.tsx
// COMPLETE FILE - Enhanced Goal-Based Chat with Backend Integration and Immediate Feedback

import { useState, useEffect, useRef } from 'react'
import { Target, Send, Plus, X, Loader2, Utensils, TrendingUp, Heart } from 'lucide-react'

interface Goal {
  id: string
  name: string
  type: string
  current_weight: number
  target_weight: number
  target_calories: number
  bmi?: number
  dietary_preferences?: string[]
}

interface Message {
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  nutritionalAnalysis?: Record<string, string>
  immediateFeedback?: boolean
}

interface Recipe {
  id: string
  title: string
  ingredients: string
  instructions: string
  estimated_calories: number
  matched_for: string
}

const API_BASE = 'http://localhost:8000'

export default function GoalBasedChat() {
  const [goals, setGoals] = useState<Goal[]>([])
  const [currentGoal, setCurrentGoal] = useState<Goal | null>(null)
  const [showGoalForm, setShowGoalForm] = useState(false)
  const [messages, setMessages] = useState<Message[]>([])
  const [inputMessage, setInputMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [mealSuggestions, setMealSuggestions] = useState<Recipe[]>([])
  const [showRecipes, setShowRecipes] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  const [conversationData, setConversationData] = useState({
    meals: { breakfast: [], lunch: [], dinner: [], snacks: [] },
    mood: null,
    steps: null,
    sleep: null,
    heart_rate: null
  })

  const [goalForm, setGoalForm] = useState({
    name: '',
    type: 'weight_loss',
    target_weight: '',
    current_weight: '',
    height: '',
    age: '30',
    target_calories: '',
    dietary_preferences: [] as string[],
    restrictions: '',
    timeline_weeks: 12,
    activity_level: 'moderate'
  })

  useEffect(() => {
    loadGoals()
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const loadGoals = async () => {
    try {
      const userId = localStorage.getItem('user_id') || 'default_user'
      const response = await fetch(`${API_BASE}/goals/${userId}`)
      if (response.ok) {
        const data = await response.json()
        setGoals(data.goals || [])
        if (data.goals && data.goals.length > 0) {
          const goal = data.goals[0]
          setCurrentGoal(goal)
          
          setMessages([{
            role: 'assistant',
            content: `Hey! I'm here to help you reach ${goal.target_weight}kg. Let's start by tracking your meals today. What did you have for breakfast? 🍳`,
            timestamp: new Date().toISOString()
          }])
        }
      }
    } catch (error) {
      console.error('Failed to load goals:', error)
    }
  }

  const createGoal = async () => {
    // Validate required fields
    if (!goalForm.name.trim()) {
      alert('Please enter a goal name')
      return
    }
    
    const currentWeight = parseFloat(goalForm.current_weight)
    const targetWeight = parseFloat(goalForm.target_weight)
    
    if (isNaN(currentWeight) || currentWeight <= 0) {
      alert('Please enter a valid current weight (positive number)')
      return
    }
    
    if (isNaN(targetWeight) || targetWeight <= 0) {
      alert('Please enter a valid target weight (positive number)')
      return
    }

    setLoading(true)
    try {
      const userId = localStorage.getItem('user_id') || 'default_user'
      localStorage.setItem('user_id', userId)
      
      const response = await fetch(`${API_BASE}/goals/create`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          goal_data: goalForm
        })
      })

      if (response.ok) {
        const data = await response.json()
        const newGoal = data.goal
        setGoals([...goals, newGoal])
        setCurrentGoal(newGoal)
        setShowGoalForm(false)
        
        setMessages([{
          role: 'assistant',
          content: `Awesome! Let's crush this ${newGoal.name} goal together! 💪 Your target is ${newGoal.target_calories} calories per day. What did you eat for breakfast today?`,
          timestamp: new Date().toISOString()
        }])
      } else {
        const errorText = await response.text()
        console.error('Create goal failed:', errorText)
        try {
          const errorData = JSON.parse(errorText)
          alert(`Failed to create goal: ${errorData.detail || 'Unknown error'}`)
        } catch {
          alert(`Failed to create goal: ${errorText}`)
        }
      }
    } catch (error) {
      console.error('Failed to create goal:', error)
      alert('Failed to create goal - check console for details')
    } finally {
      setLoading(false)
    }
  }

  const sendMessage = async () => {
    if (!inputMessage.trim() || !currentGoal) return

    const userMessage: Message = {
      role: 'user',
      content: inputMessage,
      timestamp: new Date().toISOString()
    }

    setMessages(prev => [...prev, userMessage])
    const currentInput = inputMessage
    setInputMessage('')
    setLoading(true)

    try {
      const userId = localStorage.getItem('user_id') || 'default_user'
      
      const response = await fetch(`${API_BASE}/goal-chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          goal_id: currentGoal.id,
          message: currentInput,
          conversation_data: conversationData
        })
      })

      if (response.ok) {
        const data = await response.json()
        
        if (data.extracted_data) {
          setConversationData(prev => ({
            ...prev,
            ...data.extracted_data
          }))
        }

        const assistantMessage: Message = {
          role: 'assistant',
          content: data.response,
          timestamp: new Date().toISOString(),
          nutritionalAnalysis: data.nutritional_analysis,
          immediateFeedback: data.immediate_feedback
        }

        setMessages(prev => [...prev, assistantMessage])

        if (data.recipe_requested) {
          await getMealSuggestions()
          setShowRecipes(true)
        }
      }
    } catch (error) {
      console.error('Chat error:', error)
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: "I'm having trouble connecting. Let's keep tracking though! 💪",
        timestamp: new Date().toISOString()
      }])
    } finally {
      setLoading(false)
    }
  }

  const getMealSuggestions = async () => {
    try {
      const hour = new Date().getHours()
      let mealType = 'lunch'
      if (hour >= 5 && hour < 11) mealType = 'breakfast'
      else if (hour >= 11 && hour < 15) mealType = 'lunch'
      else if (hour >= 17 && hour < 22) mealType = 'dinner'
      else mealType = 'snacks'

      const response = await fetch(`${API_BASE}/goal-meal-suggestions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          goal_id: currentGoal!.id,
          mood: conversationData.mood,
          meal_type: mealType,
          k: 6
        })
      })

      if (response.ok) {
        const data = await response.json()
        setMealSuggestions(data.suggestions || [])
      }
    } catch (error) {
      console.error('Failed to get meal suggestions:', error)
    }
  }

  const dietaryPreferences = [
    'Vegetarian', 'Vegan', 'Gluten-Free', 
    'Dairy-Free', 'Low-Carb', 'Keto',
    'Paleo', 'Mediterranean', 'High-Protein'
  ]

  const activityLevels = [
    { value: 'sedentary', label: 'Sedentary (little/no exercise)' },
    { value: 'light', label: 'Light (1-3 days/week)' },
    { value: 'moderate', label: 'Moderate (3-5 days/week)' },
    { value: 'active', label: 'Active (6-7 days/week)' },
    { value: 'very_active', label: 'Very Active (intense daily)' }
  ]

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-green-50 dark:from-gray-900 dark:via-black dark:to-gray-900 p-4">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6 mb-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Target className="w-8 h-8 text-blue-600" />
              <div>
                <h1 className="text-2xl font-bold text-gray-800 dark:text-white">Goal Mode</h1>
                <p className="text-sm text-gray-600 dark:text-gray-400">AI-powered nutrition coach</p>
              </div>
            </div>
            {!currentGoal && (
              <button
                onClick={() => setShowGoalForm(true)}
                className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors"
              >
                <Plus className="w-4 h-4" />
                Create Goal
              </button>
            )}
          </div>

          {currentGoal && (
            <div className="mt-4 p-4 bg-gradient-to-r from-blue-50 to-green-50 dark:from-blue-900/20 dark:to-green-900/20 rounded-lg border border-blue-200 dark:border-blue-700">
              <div className="flex items-center justify-between">
                <div className="flex-1">
                  <h3 className="font-semibold text-gray-800 dark:text-white flex items-center gap-2">
                    <TrendingUp className="w-4 h-4" />
                    {currentGoal.name}
                  </h3>
                  <div className="flex items-center gap-4 mt-2 text-sm text-gray-600 dark:text-gray-400">
                    <span className="flex items-center gap-1">
                      ⚖️ {currentGoal.current_weight}kg → {currentGoal.target_weight}kg
                    </span>
                    <span className="flex items-center gap-1">
                      🎯 {currentGoal.target_calories} cal/day
                    </span>
                    {currentGoal.bmi && (
                      <span className="flex items-center gap-1">
                        📊 BMI: {currentGoal.bmi}
                      </span>
                    )}
                  </div>
                  {currentGoal.dietary_preferences && currentGoal.dietary_preferences.length > 0 && (
                    <div className="flex flex-wrap gap-2 mt-2">
                      {currentGoal.dietary_preferences.map(pref => (
                        <span key={pref} className="px-2 py-1 bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 text-xs rounded-full">
                          {pref}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Goal Form Modal */}
        {showGoalForm && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
            <div className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
              <div className="p-6">
                <div className="flex items-center justify-between mb-6">
                  <h2 className="text-2xl font-bold text-gray-800 dark:text-white">Create Your Goal</h2>
                  <button
                    onClick={() => setShowGoalForm(false)}
                    className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
                  >
                    <X className="w-6 h-6" />
                  </button>
                </div>

                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                      Goal Name *
                    </label>
                    <input
                      type="text"
                      value={goalForm.name}
                      onChange={(e) => setGoalForm({...goalForm, name: e.target.value})}
                      placeholder="e.g., Lose 10kg in 3 months"
                      className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        Goal Type
                      </label>
                      <select
                        value={goalForm.type}
                        onChange={(e) => setGoalForm({...goalForm, type: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                      >
                        <option value="weight_loss">Weight Loss</option>
                        <option value="weight_gain">Weight Gain</option>
                        <option value="maintenance">Maintenance</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        Activity Level
                      </label>
                      <select
                        value={goalForm.activity_level}
                        onChange={(e) => setGoalForm({...goalForm, activity_level: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                      >
                        {activityLevels.map(level => (
                          <option key={level.value} value={level.value}>{level.label}</option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        Current Weight (kg) *
                      </label>
                      <input
                        type="number"
                        value={goalForm.current_weight}
                        onChange={(e) => setGoalForm({...goalForm, current_weight: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        Target Weight (kg) *
                      </label>
                      <input
                        type="number"
                        value={goalForm.target_weight}
                        onChange={(e) => setGoalForm({...goalForm, target_weight: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        Height (cm)
                      </label>
                      <input
                        type="number"
                        value={goalForm.height}
                        onChange={(e) => setGoalForm({...goalForm, height: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                      Dietary Preferences
                    </label>
                    <div className="flex flex-wrap gap-2">
                      {dietaryPreferences.map(pref => (
                        <button
                          key={pref}
                          type="button"
                          onClick={() => {
                            const current = goalForm.dietary_preferences || []
                            if (current.includes(pref)) {
                              setGoalForm({
                                ...goalForm,
                                dietary_preferences: current.filter(p => p !== pref)
                              })
                            } else {
                              setGoalForm({
                                ...goalForm,
                                dietary_preferences: [...current, pref]
                              })
                            }
                          }}
                          className={`px-3 py-1 rounded-full text-sm font-medium transition-colors ${
                            (goalForm.dietary_preferences || []).includes(pref)
                              ? 'bg-blue-600 text-white'
                              : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                          }`}
                        >
                          {pref}
                        </button>
                      ))}
                    </div>
                  </div>

                  <button
                    onClick={createGoal}
                    disabled={loading}
                    className="w-full bg-blue-600 text-white py-3 rounded-lg hover:bg-blue-700 transition-colors font-medium disabled:opacity-50"
                  >
                    {loading ? 'Creating...' : 'Create Goal & Start Tracking'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Main Content */}
        {currentGoal && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Chat Area */}
            <div className="lg:col-span-2 bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-gray-800 dark:text-white">Chat with Coach</h2>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-gray-500">Powered by Groq ⚡</span>
                  <button
                    onClick={() => setShowRecipes(!showRecipes)}
                    className="text-sm text-blue-600 hover:text-blue-700"
                  >
                    {showRecipes ? 'Hide' : 'Show'} Recipes
                  </button>
                </div>
              </div>

              <div className="h-96 overflow-y-auto mb-4 space-y-4 p-4 bg-gray-50 dark:bg-gray-900 rounded-lg">
                {messages.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[80%] rounded-lg ${
                        msg.role === 'user'
                          ? 'bg-blue-600 text-white p-4'
                          : msg.immediateFeedback
                          ? 'bg-gradient-to-br from-green-50 to-blue-50 dark:from-green-900/30 dark:to-blue-900/30 border-2 border-green-300 dark:border-green-700 shadow-lg'
                          : 'bg-white dark:bg-gray-700 text-gray-800 dark:text-white shadow-md p-4'
                      }`}
                    >
                      {msg.role === 'assistant' && msg.immediateFeedback && (
                        <div className="mb-3 pb-3 border-b border-green-200 dark:border-green-700">
                          <div className="flex items-center gap-2 mb-2">
                            <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse"></div>
                            <span className="text-xs font-semibold text-green-700 dark:text-green-400 uppercase">
                              Instant Nutrition Analysis
                            </span>
                          </div>
                          
                          {msg.nutritionalAnalysis && (
                            <div className="grid grid-cols-2 gap-2 p-3 bg-white/50 dark:bg-gray-800/50 rounded-lg">
                              {Object.entries(msg.nutritionalAnalysis).map(([key, value]) => (
                                <div key={key} className="text-xs">
                                  <span className="font-medium text-gray-600 dark:text-gray-400">{key}:</span>
                                  <span className="ml-1 text-gray-800 dark:text-white font-semibold">{value}</span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                      
                      <div className={msg.immediateFeedback ? 'p-4' : ''}>
                        <p className="whitespace-pre-wrap text-gray-800 dark:text-white">{msg.content}</p>
                        
                        {msg.immediateFeedback && (
                          <div className="mt-3 flex items-center gap-2 text-xs text-green-600 dark:text-green-400">
                            <Heart className="w-3 h-3" />
                            <span>Meal logged successfully!</span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="flex justify-start">
                    <div className="bg-white dark:bg-gray-700 rounded-lg p-4 shadow-md flex items-center gap-2">
                      <Loader2 className="w-5 h-5 animate-spin text-blue-600" />
                      <span className="text-sm text-gray-600 dark:text-gray-400">Analyzing nutrition...</span>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
                  placeholder="Tell me about your meal... or ask 'suggest recipes'"
                  className="flex-1 px-4 py-3 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  disabled={loading}
                />
                <button
                  onClick={sendMessage}
                  disabled={loading || !inputMessage.trim()}
                  className="bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50"
                >
                  {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Send className="w-5 h-5" />}
                </button>
              </div>
            </div>

            {/* Meal Suggestions */}
            <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
              <div className="flex items-center gap-2 mb-4">
                <Utensils className="w-5 h-5 text-green-600" />
                <h2 className="text-lg font-semibold text-gray-800 dark:text-white">Recipe Suggestions</h2>
              </div>

              {!showRecipes ? (
                <div className="text-center text-gray-500 dark:text-gray-400 mt-10">
                  <p className="text-sm mb-4">Ask me "suggest recipes" or "what should I eat"</p>
                  <button
                    onClick={() => {
                      setInputMessage("suggest recipes for me")
                    }}
                    className="text-blue-600 hover:text-blue-700 text-sm font-medium"
                  >
                    Get Recipe Suggestions →
                  </button>
                </div>
              ) : mealSuggestions.length === 0 ? (
                <div className="text-center text-gray-500 dark:text-gray-400 mt-10">
                  <Loader2 className="w-6 h-6 animate-spin mx-auto mb-2" />
                  <p className="text-sm">Finding perfect recipes...</p>
                </div>
              ) : (
                <div className="space-y-3 max-h-[500px] overflow-y-auto">
                  {mealSuggestions.map((recipe, idx) => (
                    <div
                      key={idx}
                      className="p-4 bg-gradient-to-r from-green-50 to-blue-50 dark:from-green-900/20 dark:to-blue-900/20 rounded-lg border border-green-200 dark:border-green-700 hover:shadow-md transition-shadow cursor-pointer"
                      onClick={() => setInputMessage(`I had ${recipe.title}`)}
                    >
                      <h4 className="font-semibold text-gray-800 dark:text-white text-sm mb-1">
                        {recipe.title}
                      </h4>
                      <p className="text-xs text-gray-600 dark:text-gray-400 line-clamp-2 mb-2">
                        {recipe.ingredients}
                      </p>
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-green-600 dark:text-green-400">
                          ~{recipe.estimated_calories} cal
                        </span>
                        <span className="text-gray-500">
                          Click to log
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}