import { useState, useRef, useEffect } from 'react'
import { Send, Loader2, Bot, User, ImagePlus, Mic } from 'lucide-react'
import { api } from '../services/api'
import type { Message, ConversationData } from '../types'
import { format } from 'date-fns'

interface ChatInterfaceProps {
  conversationData: ConversationData
  onDataUpdate: (data: ConversationData) => void
}

export default function ChatInterface({ conversationData, onDataUpdate }: ChatInterfaceProps) {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'ai',
      content: "Hi! I'm your AI Health Coach. How are you feeling today?",
      time: new Date(),
    },
  ])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [waitingFor, setWaitingFor] = useState<string | null>('mood')
  const [isRecording, setIsRecording] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const scrollToBottom = () => {
    const container = messagesEndRef.current?.parentElement
    if (container) {
      const isNearBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 100
      if (isNearBottom) {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'nearest' })
      }
    }
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const handleSend = async () => {
    if (!input.trim() || isLoading) return

    const userMessage: Message = {
      role: 'user',
      content: input,
      time: new Date(),
    }

    setMessages(prev => [...prev, userMessage])
    setInput('')
    setIsLoading(true)

    try {
      const response = await api.chat(
        conversationData.user_id,
        input,
        conversationData,
        waitingFor
      )

      const aiMessage: Message = {
        role: 'ai',
        content: response.response,
        time: new Date(),
        mood: response.mood,
      }

      setMessages(prev => [...prev, aiMessage])

      if (response.mood) {
        onDataUpdate({
          ...conversationData,
          mood: response.mood,
        })
      }

      setWaitingFor(response.next_question)

      if (response.analysis_complete && response.feedback) {
        setTimeout(() => {
          const feedbackMessage: Message = {
            role: 'ai',
            content: response.feedback!,
            time: new Date(),
          }
          setMessages(prev => [...prev, feedbackMessage])
        }, 500)
      }
    } catch (error) {
      console.error('Chat error:', error)
      const errorMessage: Message = {
        role: 'ai',
        content: 'Sorry, I encountered an error. Please try again.',
        time: new Date(),
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setIsLoading(false)
    }
  }

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleImageUpload = () => {
    fileInputRef.current?.click()
  }

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      console.log('Image selected:', file.name)
    }
  }

  const handleVoiceToggle = () => {
    setIsRecording(!isRecording)
    console.log('Voice recording:', !isRecording)
  }

  return (
    <div className="card-gradient rounded-2xl shadow-xl flex flex-col h-full">
      <div className="px-6 py-4 border-b border-gray-200 dark:border-[#2d2d2d] bg-gray-50 dark:bg-[#161616] rounded-t-2xl">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-gray-200 dark:bg-[#3d3d3d] rounded-lg flex items-center justify-center">
            <Bot className="w-6 h-6 text-gray-700 dark:text-gray-300" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">fitbot</h2>
            <p className="text-sm text-gray-600 dark:text-gray-400">
              {waitingFor ? `Waiting for: ${waitingFor}` : 'Ready to help'}
            </p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.map((message, index) => (
          <div
            key={index}
            className={`flex gap-3 animate-slide-in ${
              message.role === 'user' ? 'flex-row-reverse' : 'flex-row'
            }`}
          >
            <div
              className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${
                message.role === 'user'
                  ? 'bg-gray-900 dark:bg-white'
                  : 'bg-gray-200 dark:bg-gray-700'
              }`}
            >
              {message.role === 'user' ? (
                <User className="w-5 h-5 text-white dark:text-gray-900" />
              ) : (
                <Bot className="w-5 h-5 text-gray-700 dark:text-gray-300" />
              )}
            </div>

            <div
              className={`flex-1 max-w-[80%] ${
                message.role === 'user' ? 'text-right' : 'text-left'
              }`}
            >
              <div
                className={`inline-block px-4 py-3 rounded-2xl ${
                  message.role === 'user'
                    ? 'chat-bubble-user'
                    : 'chat-bubble-ai'
                }`}
              >
                <p className={`text-sm whitespace-pre-wrap ${
                  message.role === 'user' ? 'text-white dark:text-gray-900' : 'text-gray-800 dark:text-gray-200'
                }`}>
                  {message.content}
                </p>
              </div>
              <p className="text-xs text-gray-500 dark:text-gray-500 mt-1 px-2">
                {format(message.time, 'HH:mm')}
              </p>
            </div>
          </div>
        ))}

        {isLoading && (
          <div className="flex gap-3 animate-slide-in">
            <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 bg-gray-200 dark:bg-[#3d3d3d]">
              <Bot className="w-5 h-5 text-gray-700 dark:text-gray-300" />
            </div>
            <div className="chat-bubble-ai px-4 py-3 rounded-2xl">
              <Loader2 className="w-5 h-5 text-gray-900 dark:text-white animate-spin" />
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="px-6 py-4 border-t border-gray-200 dark:border-[#2d2d2d] bg-gray-50 dark:bg-[#2d2d2d] rounded-b-2xl">
        <div className="flex items-center gap-2 bg-gray-100 dark:bg-[#3d3d3d] rounded-full px-4 py-2.5 border border-gray-300 dark:border-[#4d4d4d]">
          <button
            onClick={handleImageUpload}
            className="p-2 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-full transition-colors"
            aria-label="Upload image"
            disabled={isLoading}
          >
            <ImagePlus className="w-5 h-5 text-gray-600 dark:text-gray-400" />
          </button>
          
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={handleFileSelect}
            className="hidden"
          />
          
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask anything"
            className="flex-1 bg-transparent text-gray-900 dark:text-white placeholder-gray-500 dark:placeholder-gray-500 focus:outline-none text-sm"
            disabled={isLoading}
          />
          
          <button
            onClick={handleVoiceToggle}
            className={`p-2 rounded-full transition-colors ${
              isRecording 
                ? 'bg-red-500 hover:bg-red-600' 
                : 'hover:bg-gray-200 dark:hover:bg-gray-700'
            }`}
            aria-label="Voice input"
            disabled={isLoading}
          >
            <Mic className={`w-5 h-5 ${
              isRecording ? 'text-white' : 'text-gray-600 dark:text-gray-400'
            }`} />
          </button>
          
          <button
            onClick={handleSend}
            disabled={!input.trim() || isLoading}
            className="p-2 bg-gray-900 dark:bg-white hover:bg-gray-800 dark:hover:bg-gray-100 rounded-full transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            aria-label="Send message"
          >
            {isLoading ? (
              <Loader2 className="w-5 h-5 text-white dark:text-gray-900 animate-spin" />
            ) : (
              <Send className="w-5 h-5 text-white dark:text-gray-900" />
            )}
          </button>
        </div>
      </div>
    </div>
  )
}
