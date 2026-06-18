import { useState, useRef } from 'react'
import { Camera, Upload, Loader2, X } from 'lucide-react'
import { api } from '../services/api'

interface ImageAnalysisProps {
  onAnalysisComplete: (analysis: any) => void
}

export default function ImageAnalysis({ onAnalysisComplete }: ImageAnalysisProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [analysis, setAnalysis] = useState<any>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      setSelectedFile(file)
      setAnalysis(null)
      
      const reader = new FileReader()
      reader.onloadend = () => {
        setPreview(reader.result as string)
      }
      reader.readAsDataURL(file)
    }
  }

  const handleAnalyze = async () => {
    if (!selectedFile) return

    setIsAnalyzing(true)
    try {
      const result = await api.analyzeImage(selectedFile)
      setAnalysis(result.analysis)
      onAnalysisComplete(result.analysis)
    } catch (error) {
      console.error('Image analysis error:', error)
      alert('Failed to analyze image. Please try again.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleClear = () => {
    setSelectedFile(null)
    setPreview(null)
    setAnalysis(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  return (
    <div className="card-gradient rounded-xl shadow-lg p-6">
      <div className="flex items-center gap-3 mb-4">
        <div className="w-10 h-10 bg-gray-200 dark:bg-[#2d2d2d] rounded-lg flex items-center justify-center">
          <Camera className="w-6 h-6 text-gray-700 dark:text-gray-300" />
        </div>
        <div>
          <h3 className="font-semibold text-gray-900 dark:text-white">Food Analysis</h3>
          <p className="text-xs text-gray-600 dark:text-gray-400">Upload a meal photo</p>
        </div>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        onChange={handleFileSelect}
        className="hidden"
      />

      {!preview ? (
        <button
          onClick={() => fileInputRef.current?.click()}
          className="w-full border-2 border-dashed border-gray-300 dark:border-gray-700 rounded-xl p-8 hover:border-gray-400 dark:hover:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-800 transition-all duration-200 flex flex-col items-center gap-3"
        >
          <Upload className="w-8 h-8 text-gray-400 dark:text-gray-500" />
          <div className="text-center">
            <p className="text-sm font-medium text-gray-700 dark:text-gray-300">Upload Image</p>
            <p className="text-xs text-gray-500 dark:text-gray-400">JPG, PNG, or WEBP</p>
          </div>
        </button>
      ) : (
        <div className="space-y-3">
          <div className="relative rounded-xl overflow-hidden">
            <img
              src={preview}
              alt="Food preview"
              className="w-full h-48 object-cover"
            />
            <button
              onClick={handleClear}
              className="absolute top-2 right-2 w-8 h-8 bg-white dark:bg-gray-800 rounded-full flex items-center justify-center shadow-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
            >
              <X className="w-4 h-4 text-gray-700 dark:text-gray-300" />
            </button>
          </div>

          {!analysis && (
            <button
              onClick={handleAnalyze}
              disabled={isAnalyzing}
              className="btn-primary w-full flex items-center justify-center gap-2"
            >
              {isAnalyzing ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Analyzing...
                </>
              ) : (
                <>
                  <Camera className="w-4 h-4" />
                  Analyze Image
                </>
              )}
            </button>
          )}

          {analysis && (
            <div className="bg-gray-100 dark:bg-[#2d2d2d] rounded-lg p-4 border border-gray-200 dark:border-[#3d3d3d] space-y-2">
              <h4 className="font-semibold text-gray-900 dark:text-white text-sm mb-3">Analysis Results</h4>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between items-center">
                  <span className="text-gray-600 dark:text-gray-400">Meal:</span>
                  <span className="font-medium text-gray-900 dark:text-white text-right">{analysis.Meal}</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-gray-600 dark:text-gray-400">Calories:</span>
                  <span className="font-medium text-gray-900 dark:text-white">{analysis.Calories}</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-gray-600 dark:text-gray-400">Protein:</span>
                  <span className="font-medium text-gray-900 dark:text-white">{analysis.Protein}</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-gray-600 dark:text-gray-400">Carbs:</span>
                  <span className="font-medium text-gray-900 dark:text-white">{analysis.Carbs}</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-gray-600 dark:text-gray-400">Fats:</span>
                  <span className="font-medium text-gray-900 dark:text-white">{analysis.Fats}</span>
                </div>
              </div>
              <button
                onClick={handleClear}
                className="btn-secondary w-full mt-3 text-sm"
              >
                Analyze Another
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
