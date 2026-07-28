import { useState, useEffect } from 'react'
import Header from './components/Header'
import DisclaimerBanner from './components/DisclaimerBanner'
import ChatWindow from './components/ChatWindow'
import InputBar from './components/InputBar'
import { sendChatMessage, checkHealth } from './api'

export default function App() {
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [wakingUp, setWakingUp] = useState(true)

  useEffect(() => {
    const pingUntilAwake = async () => {
      const start = Date.now()
      while (true) {
        try {
          await checkHealth()
          setWakingUp(false)
          return
        } catch {
          if (Date.now() - start > 30000) {
            setWakingUp(false) // give up showing the wake-up state after 30s either way
            return
          }
          await new Promise((r) => setTimeout(r, 2000))
        }
      }
    }
    pingUntilAwake()
  }, [])

  const handleSend = async (text) => {
    setMessages((prev) => [...prev, { role: 'user', content: text }])
    setLoading(true)

    try {
      const result = await sendChatMessage(text)
      setMessages((prev) => [
        ...prev,
        { role: 'bot', content: result.answer, citations: result.citations, scope: result.scope },
      ])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'bot', content: err.message, citations: [], scope: null },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
      <div className="w-full max-w-xl bg-white rounded-2xl shadow-sm border border-gray-100 flex flex-col h-[600px]">
        <Header />
        <DisclaimerBanner />
        {wakingUp ? (
          <div className="flex-1 flex items-center justify-center text-sm text-gray-400">
            Waking up the server — this can take up to a minute on free-tier hosting...
          </div>
        ) : (
          <ChatWindow messages={messages} loading={loading} />
        )}
        <InputBar onSend={handleSend} disabled={loading || wakingUp} />
      </div>
    </div>
  )
}