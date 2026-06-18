export interface ConversationData {
  mood: string | null
  meal: string | null
  steps: number | null
  sleep: number | null
  heart_rate: number | null
  fitbit_connected: boolean
  fitbit_tokens: FitbitTokens | null
  fitbit_user: string | null
  last_sync: string | null
  user_id: string
}

export interface FitbitTokens {
  access_token: string
  refresh_token: string
  expires_in: number
}

export interface FitbitData {
  success: boolean
  steps: number | null
  heart_rate: number | null
  sleep: number | null
  timestamp: string
  partial_sync?: boolean
  errors?: string[] | null
  new_tokens?: FitbitTokens
  user_name?: string
}

export interface Message {
  role: 'user' | 'ai'
  content: string
  time: Date
  mood?: string | null
}

export interface ChatResponse {
  response: string
  mood: string | null
  used_model: string
  context_snippets: any[]
  analysis_complete: boolean
  feedback: string | null
  extracted_data: {
    mood: string | null
  }
  next_question: string | null
}

export interface ImageAnalysis {
  success: boolean
  analysis: {
    Meal: string
    Ingredients: string
    Calories: string
    Protein: string
    Carbs: string
    Fats: string
    Portion: string
  }
  raw: string
}

export interface ProgressData {
  dates: string[]
  steps: number[]
  sleep: number[]
  moods: { [key: string]: number }
}
