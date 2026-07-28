import { useState } from 'react'

export default function InputBar({ onSend, disabled }) {
  const [value, setValue] = useState('')

  const handleSubmit = (e) => {
    e.preventDefault()
    const trimmed = value.trim()
    if (!trimmed || disabled) return
    onSend(trimmed)
    setValue('')
  }

  return (
    <form onSubmit={handleSubmit} className="flex gap-2 px-6 py-4 border-t border-gray-200">
      <input
        type="text"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Ask about your rights in Islamabad"
        disabled={disabled}
        className="flex-1 px-4 py-2.5 bg-gray-50 border border-gray-200 rounded-full text-sm
                   focus:outline-none focus:ring-2 focus:ring-gray-300 disabled:opacity-50"
      />
      <button
        type="submit"
        disabled={disabled}
        className="px-5 py-2.5 bg-gray-900 text-white text-sm font-medium rounded-full
                   disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-800"
      >
        Send
      </button>
    </form>
  )
}