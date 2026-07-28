const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export async function checkHealth() {
  const response = await fetch(`${API_BASE_URL}/api/health`)
  if (!response.ok) throw new Error('Health check failed')
  return response.json()
}

export async function sendChatMessage(message) {
  const response = await fetch(`${API_BASE_URL}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })

  const body = await response.json()

  if (!response.ok) {
    if (response.status === 429) {
      throw new Error(body.detail || 'Too many requests — please wait a moment and try again.')
    }
    if (response.status >= 500) {
      throw new Error('The server ran into a problem answering that. Please try again in a moment.')
    }
    throw new Error(body.detail || `Request failed with status ${response.status}`)
  }

  return body
}