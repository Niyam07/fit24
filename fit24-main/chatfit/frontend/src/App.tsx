import { useState, useEffect } from 'react'
import { Moon as MoonIcon, Sun, Target, Send, Loader2, Heart, Camera } from 'lucide-react'
import FitbitConnect from './components/FitbitConnect'
import MetricsPanel from './components/MetricsPanel'
import { api } from './services/api'
import type { ConversationData } from './types'

interface Goal {
  id: string
  name: string
  target_calories: number
  current_weight: number
  target_weight: number
  type: string
}

interface Message {
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  nutritionalAnalysis?: Record<string, string>
  immediateFeedback?: boolean
}

function ensureUserId(): string {
  const existing = localStorage.getItem('user_id')
  if (existing && existing.length > 8 && !existing.startsWith('default_user')) return existing
  const id = (window.crypto && (window.crypto as any).randomUUID) ? (window.crypto as any).randomUUID() : 'u-' + Math.random().toString(36).slice(2)
  localStorage.setItem('user_id', id)
  return id
}

function App() {
  const [conversationData, setConversationData] = useState<ConversationData>({
    mood: null,
    meal: null,
    steps: null,
    sleep: null,
    heart_rate: null,
    fitbit_connected: false,
    fitbit_tokens: null,
    fitbit_user: null,
    last_sync: null,
    user_id: ensureUserId(),
  })

  const [darkMode, setDarkMode] = useState(false)
  const [currentGoal, setCurrentGoal] = useState<Goal | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [inputMessage, setInputMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [showGoalSetup, setShowGoalSetup] = useState(false)
  const [isConnectingFitbit, setIsConnectingFitbit] = useState(false)

  // Derived state for Fitbit connection (localStorage + whoami)
  const [fitbitVerified, setFitbitVerified] = useState(false)

  const goalForm = useState({
    name: '',
    type: 'weight_loss',
    current_weight: '',
    target_weight: '',
    height: '',
    age: '30',
    activity_level: 'moderate',
    dietary_preferences: [] as string[]
  })[0]

  const setGoalForm = useState({
    name: '',
    type: 'weight_loss',
    current_weight: '',
    target_weight: '',
    height: '',
    age: '30',
    activity_level: 'moderate',
    dietary_preferences: [] as string[]
  })[1]

  useEffect(() => {
    // Check for OAuth completion in sessionStorage (for same-window redirects)
    const oauthUserId = sessionStorage.getItem('fitbit_oauth_user_id')
    const oauthConnected = sessionStorage.getItem('fitbit_oauth_connected')
    
      if (oauthUserId && oauthConnected === 'true') {
      console.log("📨 Found OAuth completion in sessionStorage:", oauthUserId)
      sessionStorage.removeItem('fitbit_oauth_user_id')
      sessionStorage.removeItem('fitbit_oauth_connected')
      
      // ⚠️ CRITICAL: Store user_id for future API calls
      localStorage.setItem('fitbit_user_id', oauthUserId)
      localStorage.setItem('fitbit_connected', 'true')

      // Process the OAuth completion
      setIsConnectingFitbit(true)
      api.verifyFitbitSession().then(async (verified) => {
        setIsConnectingFitbit(false)
        setFitbitVerified(verified)
        
        if (verified) {
          setConversationData(prev => ({
            ...prev,
            fitbit_connected: true,
            fitbit_user: oauthUserId
          }))
          await syncFitbitData()
        }
      })
    }

    // Listen for postMessage from OAuth callback
    const handleMessage = (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return
      
      if (event.data.fitbit === "connected") {
        console.log("📨 Received postMessage: Fitbit connected", event.data)
        setIsConnectingFitbit(true)
        
        // Store user_id in localStorage so subsequent calls can pass it as query param
        if (event.data.user_id) {
          localStorage.setItem('fitbit_user_id', event.data.user_id)
        }

        // Verify with polling
        api.verifyFitbitSession().then(async (verified) => {
          setIsConnectingFitbit(false)
          setFitbitVerified(verified)
          
          if (verified) {
            localStorage.setItem('fitbit_connected', 'true')
            setConversationData(prev => ({
              ...prev,
              fitbit_connected: true,
              fitbit_user: event.data.user_id || prev.fitbit_user
            }))
            await syncFitbitData()
          }
        })
      } else if (event.data.fitbit === "error") {
        console.error("📨 Received postMessage: Fitbit error", event.data)
        setIsConnectingFitbit(false)
        localStorage.removeItem('fitbit_connected')
        localStorage.removeItem('fitbit_user_id')
      }
    }

    window.addEventListener('message', handleMessage)
    return () => window.removeEventListener('message', handleMessage)
  }, [])

  useEffect(() => {
    const savedMode = localStorage.getItem('darkMode')
    if (savedMode === 'false') {
      setDarkMode(false)
      document.documentElement.classList.remove('dark')
    } else {
      setDarkMode(true)
      document.documentElement.classList.add('dark')
      localStorage.setItem('darkMode', 'true')
    }

    // ensure user_id exists in localStorage
    const uid = ensureUserId()
    setConversationData(prev => ({ ...prev, user_id: uid }))

    // Load Fitbit connection state from localStorage
    const savedFitbitConnected = localStorage.getItem('fitbit_connected') === 'true'
    const savedFitbitUser = localStorage.getItem('fitbit_user_id')
    if (savedFitbitConnected && savedFitbitUser) {
      console.log('Loading saved Fitbit connection from localStorage')
      setConversationData(prev => ({
        ...prev,
        fitbit_connected: true,
        fitbit_user: savedFitbitUser
      }))
    }

    // Check for Fitbit OAuth callback
    const urlParams = new URLSearchParams(window.location.search)
    const fitbitStatus = urlParams.get('fitbit_status')
    const urlUserId = urlParams.get('user_id')  // NEW: Extract user_id from URL
    
    if (fitbitStatus === 'success') {
      console.log('🎯 OAuth success detected, verifying connection with polling')
      setIsConnectingFitbit(true)
      
      // NEW: Store user_id from URL immediately
      if (urlUserId) {
        localStorage.setItem('fitbit_user_id', urlUserId)
        console.log(`📱 Stored user_id from URL: ${urlUserId}`)
      }
      
      // Clean up URL immediately
      const newUrl = window.location.pathname + window.location.hash
      window.history.replaceState({}, document.title, newUrl)
      
      // Use polling verification
      api.verifyFitbitSession().then(async (verified) => {
        setIsConnectingFitbit(false)
        setFitbitVerified(verified)
        
        if (verified) {
          // Update localStorage and state
          localStorage.setItem('fitbit_connected', 'true')
          const whoamiData = await api.checkFitbitConnection(urlUserId || undefined)
          if (whoamiData.user_id) {
            localStorage.setItem('fitbit_user_id', whoamiData.user_id)
            setConversationData(prev => ({
              ...prev,
              fitbit_connected: true,
              fitbit_user: whoamiData.user_id
            }))
          }
          await syncFitbitData()
        } else {
          // Clear localStorage if verification failed
          localStorage.removeItem('fitbit_connected')
          localStorage.removeItem('fitbit_user_id')
        }
      })
    } else {
      // Normal verification on page load
      api.verifyFitbitSession().then((verified) => {
        setFitbitVerified(verified)
        if (verified && !savedFitbitConnected) {
          // Update localStorage if verified but not saved
          localStorage.setItem('fitbit_connected', 'true')
          api.checkFitbitConnection(savedFitbitUser || undefined).then((data) => {
            if (data.user_id) {
              localStorage.setItem('fitbit_user_id', data.user_id)
              setConversationData(prev => ({
                ...prev,
                fitbit_connected: true,
                fitbit_user: data.user_id
              }))
            }
          })
        }
      })
    }

    loadGoal(uid)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Auto-sync Fitbit data when connection state changes or on page load
  useEffect(() => {
    if (conversationData.fitbit_connected && conversationData.fitbit_user) {
      console.log('📊 Syncing Fitbit data due to connection state change...')
      // Use a microtask to ensure state is settled
      Promise.resolve().then(() => syncFitbitData())
    }
  }, [conversationData.fitbit_connected, conversationData.fitbit_user])

  // Auto-sync Fitbit data every 5 minutes if connected
  useEffect(() => {
    const interval = setInterval(async () => {
      const fitbitConnected = localStorage.getItem('fitbit_connected') === 'true'
      if (fitbitConnected) {
        console.log('🔄 Periodic Fitbit sync...')
        await syncFitbitData()
      }
    }, 5 * 60 * 1000) // 5 minutes
    
    return () => clearInterval(interval)
  }, [])

  const loadGoal = async (userId?: string) => {
    try {
      const id = userId || (localStorage.getItem('user_id') || '')
      if (!id) {
        setShowGoalSetup(true)
        return
      }

      const res = await fetch(`/api/goals/${id}`, {
        credentials: 'include'
      })
      if (!res.ok) {
        // If backend returned 500 because the path used 'default_user', we still open goal setup
        setShowGoalSetup(true)
        return
      }
      const data = await res.json()
      if (data.goals && data.goals.length > 0) {
        setCurrentGoal(data.goals[0])
        setMessages([{
          role: 'assistant',
          content: `Hey! I'm tracking your progress toward ${data.goals[0].target_weight}kg. How are you feeling today? ðŸ˜Š`,
          timestamp: new Date().toISOString()
        }])
        setShowGoalSetup(false)
      } else {
        setShowGoalSetup(true)
      }
    } catch (err) {
      console.error('Failed to load goal:', err)
      setShowGoalSetup(true)
    }
  }

  const checkFitbitConnection = async (retries = 3, delay = 500): Promise<boolean> => {
    try {
      console.log(`Checking Fitbit connection... (attempt ${4 - retries}/3)`)
      const userId = localStorage.getItem('fitbit_user_id')
      const data = await api.checkFitbitConnection(userId || undefined)
      console.log('Fitbit connection response:', data)
      if (data.connected) {
        console.log('✅ Fitbit connected, updating state and localStorage')
        // Save to localStorage for persistence
        localStorage.setItem('fitbit_connected', 'true')
        localStorage.setItem('fitbit_user', data.user_id)
        
        setConversationData(prev => ({
          ...prev,
          fitbit_connected: true,
          fitbit_tokens: { session_cookie: true } as any,
          fitbit_user: data.user_id
        }))
        await syncFitbitData()
        return true
      } else {
        console.log('❌ Fitbit not connected')
        // Clear localStorage if not connected
        localStorage.removeItem('fitbit_connected')
        localStorage.removeItem('fitbit_user')
        return false
      }
    } catch (error) {
      console.error('Fitbit connection check failed:', error)
      if (retries > 0) {
        console.log(`⏳ Retry ${4 - retries}/3 in ${delay}ms...`)
        await new Promise(resolve => setTimeout(resolve, delay))
        return checkFitbitConnection(retries - 1, delay * 2)  // Exponential backoff
      }
      return false
    }
  }

  const syncFitbitData = async () => {
    try {
      // Pass user_id explicitly since cookies may not work across ports
      const userId = conversationData.fitbit_user || localStorage.getItem('fitbit_user_id')
      
      if (!userId) {
        console.warn('No user_id available for Fitbit sync')
        return
      }
      
      console.log(`📊 Syncing Fitbit data for user: ${userId}`)
      const data = await api.syncStoredFitbitData(userId)
      
      if (data && data.success) {
        console.log('✅ Fitbit sync successful:', {
          steps: data.steps,
          heart_rate: data.heart_rate,
          sleep: data.sleep
        })
        
        setConversationData(prev => ({
          ...prev,
          steps: data.steps !== null ? data.steps : prev.steps,
          heart_rate: data.heart_rate !== null ? data.heart_rate : prev.heart_rate,
          sleep: data.sleep !== null ? data.sleep : prev.sleep,
          last_sync: new Date().toISOString(),
          fitbit_user: data.user_name || prev.fitbit_user
        }))
      } else {
        console.warn('Fitbit sync returned no data or success=false:', data)
      }
    } catch (error) {
      console.error('❌ Fitbit sync error:', error)
    }
  }

  const handleFitbitConnect = async () => {
    try {
      const response = await api.getFitbitAuthUrl(window.location.origin)
      window.location.href = response.auth_url
    } catch (error) {
      console.error('Fitbit auth error:', error)
    }
  }

  const handleFitbitDisconnect = async () => {
    if (confirm('Disconnect Fitbit?')) {
      setConversationData(prev => ({
        ...prev,
        fitbit_connected: false,
        fitbit_tokens: null,
        fitbit_user: null,
        steps: null,
        sleep: null,
        heart_rate: null
      }))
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

    try {
      const userId = localStorage.getItem('user_id') || ensureUserId()
      localStorage.setItem('user_id', userId)

      const response = await fetch('/api/goals/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ user_id: userId, goal_data: goalForm })
      })

      if (response.ok) {
        const data = await response.json()
        setCurrentGoal(data.goal)
        setShowGoalSetup(false)
        setMessages([{
          role: 'assistant',
          content: `Awesome! Let's crush your ${data.goal.name} goal! ðŸ’ª I'll track your ${data.goal.target_calories} cal/day target. What did you eat today?`,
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
      console.error('Goal creation failed:', error)
      alert('Failed to create goal - check console for details')
    }
  }

  const sendMessage = async () => {
    if (!inputMessage.trim()) return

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
      const userId = localStorage.getItem('user_id') || ensureUserId()
      const endpoint = currentGoal ? '/api/goal-chat' : '/api/chat'

      const payload = currentGoal
        ? {
            user_id: userId,
            goal_id: currentGoal.id,
            message: currentInput,
            conversation_data: conversationData
          }
        : {
            user_id: userId,
            message: currentInput,
            conversation_data: conversationData
          }

      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(payload)
      })

      if (response.ok) {
        const data = await response.json()
        if (data.extracted_data) {
          setConversationData(prev => ({ ...prev, ...data.extracted_data }))
        }

        const assistantMessage: Message = {
          role: 'assistant',
          content: data.response || (data.immediate_feedback ? data.immediate_feedback : 'Thanks!'),
          timestamp: new Date().toISOString(),
          nutritionalAnalysis: data.nutritional_analysis || data.analysis,
          immediateFeedback: !!data.immediate_feedback
        }

        setMessages(prev => [...prev, assistantMessage])
      } else {
        const text = await response.text()
        console.error('Chat error response:', text)
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: "I'm having trouble connecting. Let's keep tracking! ðŸ’ª",
          timestamp: new Date().toISOString()
        }])
      }
    } catch (error) {
      console.error('Chat error:', error)
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: "I'm having trouble connecting. Let's keep tracking! ðŸ’ª",
        timestamp: new Date().toISOString()
      }])
    } finally {
      setLoading(false)
    }
  }

  const toggleDarkMode = () => {
    const newMode = !darkMode
    setDarkMode(newMode)
    if (newMode) {
      document.documentElement.classList.add('dark')
      localStorage.setItem('darkMode', 'true')
    } else {
      document.documentElement.classList.remove('dark')
      localStorage.setItem('darkMode', 'false')
    }
  }

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    setLoading(true)
    try {
      const formData = new FormData()
      formData.append('file', file)

      const userId = localStorage.getItem('user_id') || ensureUserId()
      const url = currentGoal
        ? `/api/analyze-image?goal_id=${currentGoal.id}&user_id=${userId}`
        : `/api/analyze-image?user_id=${userId}`

      const response = await fetch(url, {
        method: 'POST',
        credentials: 'include',
        body: formData
      })

      if (response.ok) {
        const data = await response.json()
        setMessages(prev => [
          ...prev,
          {
            role: 'user',
            content: `ðŸ“¸ Uploaded image of ${data.analysis?.Meal || 'Unknown meal'}`,
            timestamp: new Date().toISOString()
          },
          {
            role: 'assistant',
            content: data.immediate_feedback || `I analyzed your ${data.analysis?.Meal || 'meal'}! Here's what I found.`,
            timestamp: new Date().toISOString(),
            nutritionalAnalysis: data.analysis,
            immediateFeedback: !!data.immediate_feedback
          }
        ])
      } else {
        console.error('Image upload failed', await response.text())
      }
    } catch (error) {
      console.error('Image upload failed:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen p-4 md:p-6 lg:p-8 bg-white dark:bg-black">
      <header className="max-w-7xl mx-auto mb-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <h1 className="text-4xl font-black text-gray-900 dark:text-white">
              fit<span className="font-light">24</span>
            </h1>
            <p className="text-xs text-gray-600 dark:text-gray-400">Your 24/7 fitness companion</p>
          </div>
          <div className="flex items-center gap-3">
            {conversationData.fitbit_connected && (
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-green-500/10 border border-green-500/30">
                <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                <span className="text-xs font-medium text-green-600 dark:text-green-400">
                  {conversationData.fitbit_user ? `${conversationData.fitbit_user}` : 'Fitbit Connected'}
                </span>
              </div>
            )}
            {currentGoal && (
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-blue-500/10 border border-blue-500/30">
                <Target className="w-3 h-3 text-blue-600 dark:text-blue-400" />
                <span className="text-xs font-medium text-blue-600 dark:text-blue-400">
                  {currentGoal.current_weight}â†’{currentGoal.target_weight}kg
                </span>
              </div>
            )}
            <button onClick={toggleDarkMode} className="w-8 h-8 rounded-full bg-gray-200 dark:bg-gray-800 hover:bg-gray-300 dark:hover:bg-gray-700 transition-all flex items-center justify-center">
              {darkMode ? <Sun className="w-4 h-4" /> : <MoonIcon className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </header>

      {showGoalSetup && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <div className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl max-w-2xl w-full p-6">
            <h2 className="text-2xl font-bold mb-4">Set Your Goal</h2>
            <div className="space-y-4">
              <input
                type="text"
                placeholder="Goal name (e.g., Lose 10kg)"
                value={goalForm.name}
                onChange={(e) => setGoalForm({...goalForm, name: e.target.value})}
                className="w-full px-4 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600"
              />
              <div className="grid grid-cols-2 gap-4">
                <input
                  type="number"
                  placeholder="Current weight (kg)"
                  value={goalForm.current_weight}
                  onChange={(e) => setGoalForm({...goalForm, current_weight: e.target.value})}
                  className="px-4 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600"
                />
                <input
                  type="number"
                  placeholder="Target weight (kg)"
                  value={goalForm.target_weight}
                  onChange={(e) => setGoalForm({...goalForm, target_weight: e.target.value})}
                  className="px-4 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600"
                />
              </div>
              <button
                onClick={createGoal}
                className="w-full bg-blue-600 text-white py-3 rounded-lg hover:bg-blue-700"
              >
                Create Goal & Start Tracking
              </button>
              <button
                onClick={() => setShowGoalSetup(false)}
                className="w-full text-gray-600 dark:text-gray-400 text-sm"
              >
                Skip for now
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="max-w-7xl mx-auto">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-1 space-y-6">
            <FitbitConnect
              connected={fitbitVerified && conversationData.fitbit_connected}
              lastSync={conversationData.last_sync}
              fitbitUser={conversationData.fitbit_user}
              onConnect={handleFitbitConnect}
              onSync={syncFitbitData}
              onDisconnect={handleFitbitDisconnect}
              isConnecting={isConnectingFitbit}
            />
            <MetricsPanel
              steps={conversationData.steps}
              heartRate={conversationData.heart_rate}
              sleep={conversationData.sleep}
              mood={conversationData.mood}
            />
          </div>

          <div className="lg:col-span-2">
            <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold">AI Health Coach</h2>
                {currentGoal && (
                  <span className="text-xs text-gray-500">{currentGoal.target_calories} cal/day target</span>
                )}
              </div>

              <div className="h-96 overflow-y-auto mb-4 space-y-4 p-4 bg-gray-50 dark:bg-gray-900 rounded-lg">
                {messages.map((msg, idx) => (
                  <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-[80%] rounded-lg ${
                      msg.role === 'user'
                        ? 'bg-blue-600 text-white p-4'
                        : msg.immediateFeedback
                        ? 'bg-gradient-to-br from-green-50 to-blue-50 dark:from-green-900/30 dark:to-blue-900/30 border-2 border-green-300 dark:border-green-700 p-4'
                        : 'bg-white dark:bg-gray-700 p-4'
                    }`}>
                      {msg.role === 'assistant' && msg.immediateFeedback && msg.nutritionalAnalysis && (
                        <div className="mb-3 pb-3 border-b border-green-200 dark:border-green-700">
                          <div className="flex items-center gap-2 mb-2">
                            <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                            <span className="text-xs font-semibold text-green-700 dark:text-green-400 uppercase">
                              Instant Nutrition Analysis
                            </span>
                          </div>
                          <div className="grid grid-cols-2 gap-2 p-3 bg-white/50 dark:bg-gray-800/50 rounded-lg">
                            {Object.entries(msg.nutritionalAnalysis).slice(0, 6).map(([key, value]) => (
                              <div key={key} className="text-xs">
                                <span className="font-medium text-gray-600 dark:text-gray-400">{key}:</span>
                                <span className="ml-1 text-gray-800 dark:text-white font-semibold">{value}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                      <div>
                        <p className="whitespace-pre-wrap">{msg.content}</p>
                        {msg.immediateFeedback && (
                          <div className="mt-3 flex items-center gap-2 text-xs text-green-600 dark:text-green-400">
                            <Heart className="w-3 h-3" />
                            <span>Meal logged!</span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="flex justify-start">
                    <div className="bg-white dark:bg-gray-700 rounded-lg p-4 flex items-center gap-2">
                      <Loader2 className="w-5 h-5 animate-spin text-blue-600" />
                      <span className="text-sm">Analyzing...</span>
                    </div>
                  </div>
                )}
              </div>

              <div className="flex gap-2">
                <label className="cursor-pointer">
                  <input type="file" accept="image/*" onChange={handleImageUpload} className="hidden" />
                  <div className="p-3 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600">
                    <Camera className="w-5 h-5" />
                  </div>
                </label>
                <input
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
                  placeholder="Tell me what you ate... or upload a photo"
                  className="flex-1 px-4 py-3 border rounded-lg dark:bg-gray-700 dark:border-gray-600"
                  disabled={loading}
                />
                <button
                  onClick={sendMessage}
                  disabled={loading || !inputMessage.trim()}
                  className="bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 disabled:opacity-50"
                >
                  {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Send className="w-5 h-5" />}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default App