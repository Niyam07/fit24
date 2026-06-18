import axios from 'axios'
import type { ChatResponse, ImageAnalysis } from '../types'

const API_BASE = '/api'

const apiClient = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
    'Cache-Control': 'no-cache',
    'Pragma': 'no-cache'
  },
  withCredentials: true,
})

// Add request interceptor for debugging
apiClient.interceptors.request.use((config) => {
  console.log(`🚀 API Request: ${config.method?.toUpperCase()} ${config.url}`, config.params)
  return config
})

// Add response interceptor for debugging
apiClient.interceptors.response.use(
  (response) => {
    console.log(`✅ API Response: ${response.status} ${response.config.url}`)
    return response
  },
  async (error) => {
    const config = error.config
    console.error(`❌ API Error: ${error.response?.status} ${config?.url}`, error.response?.data)

    // Retry logic for 401 errors or network errors
    if ((error.response?.status === 401 || !error.response) && !config._retry) {
      config._retry = true
      console.log('🔄 Retrying request...')
      await new Promise(resolve => setTimeout(resolve, 1000))
      return apiClient(config)
    }

    return Promise.reject(error)
  }
)

export const api = {
  getHealth: async () => {
    const { data } = await apiClient.get('/')
    return data
  },

  getDebug: async () => {
    const { data } = await apiClient.get('/debug')
    return data
  },

  getFitbitAuthUrl: async (frontendBase?: string) => {
    const params = frontendBase ? { frontend_base: frontendBase } : undefined
    const { data } = await apiClient.get('/fitbit/login', { params })
    return data
  },

  syncStoredFitbitData: async (userId?: string) => {
    // Get user_id from parameter or localStorage
    const user_id = userId || localStorage.getItem('fitbit_user_id')
    
    if (!user_id) {
      console.error('❌ No user_id available for sync')
      throw new Error('No user_id available - please reconnect Fitbit')
    }
    
    console.log('🔑 Syncing Fitbit data with user_id:', user_id)
    
    const { data } = await apiClient.get('/fitbit/sync-stored', { 
      params: { user_id }
    })
    return data
  },

  getLatestFitbitData: async () => {
    const { data } = await apiClient.get('/fitbit/latest')
    return data
  },

  checkFitbitConnection: async (userId?: string) => {
    // Get user_id from parameter or localStorage
    const user_id = userId || localStorage.getItem('fitbit_user_id')
    
    console.log('🔑 Checking Fitbit connection with user_id:', user_id)
    
    const params = user_id ? { user_id } : {}
    const { data } = await apiClient.get('/fitbit/whoami', { params })
    return data
  },

  verifyFitbitSession: async (): Promise<boolean> => {
    const maxAttempts = 10
    const interval = 300

    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      try {
        console.log(`🔍 Verifying Fitbit session (attempt ${attempt + 1}/${maxAttempts})`)
        
        // Get user_id from localStorage
        const user_id = localStorage.getItem('fitbit_user_id')
        console.log('🔑 Using user_id from localStorage:', user_id)
        
        const params = user_id ? { user_id } : {}
        const { data } = await apiClient.get('/fitbit/whoami', {
          params,
          timeout: 5000,
          headers: {
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache'
          }
        })

        if (data.connected) {
          console.log('✅ Fitbit session verified!')
          // Update localStorage with returned user_id
          if (data.user_id) {
            localStorage.setItem('fitbit_user_id', data.user_id)
          }
          return true
        }

        console.log('⏳ Session not ready yet, waiting...')
        await new Promise(resolve => setTimeout(resolve, interval))
      } catch (error) {
        console.error(`❌ Verification attempt ${attempt + 1} failed:`, error)
        await new Promise(resolve => setTimeout(resolve, interval))
      }
    }

    console.error('❌ Fitbit session verification failed after all attempts')
    return false
  },

  chat: async (
    userId: string,
    message: string,
    conversationData: any,
    waitingFor: string | null = null,
    deterministic: boolean | null = null
  ): Promise<ChatResponse> => {
    const { data } = await apiClient.post('/chat', {
      user_id: userId,
      message,
      conversation_data: conversationData,
      waiting_for: waitingFor,
      deterministic,
    })
    return data
  },

  analyzeImage: async (file: File): Promise<ImageAnalysis> => {
    const formData = new FormData()
    formData.append('file', file)

    const { data } = await apiClient.post('/analyze-image', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },
}