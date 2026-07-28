import CitationChip from './CitationChip'
import ScopeBadge from './ScopeBadge'

// These must stay in sync with backend/app/api/routes.py's message
// constants -- used here only to detect and visually flag
// declined/no-match blocks, not to duplicate backend logic.
const DECLINE_MARKERS = [
  "isn't covered here",
  'No sufficiently relevant statute text was found',
  'Something went wrong generating an answer',
]

function isDeclinedBlock(text) {
  return DECLINE_MARKERS.some((marker) => text.includes(marker))
}

// Splits a merged answer on the 'On "...":' labels added by routes.py
// for multi-part (compound) questions. Single-part answers have no
// such label and are returned as one block with subQuestion: null.
function splitIntoBlocks(answer) {
  const labelPattern = /On "([^"]+)":\n/g
  const matches = [...answer.matchAll(labelPattern)]

  if (matches.length === 0) {
    return [{ subQuestion: null, body: answer }]
  }

  const blocks = []
  for (let i = 0; i < matches.length; i++) {
    const start = matches[i].index + matches[i][0].length
    const end = i + 1 < matches.length ? matches[i + 1].index : answer.length
    blocks.push({
      subQuestion: matches[i][1],
      body: answer.slice(start, end).trim(),
    })
  }
  return blocks
}

export default function MessageBubble({ role, content, citations, scope }) {
  if (role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[75%] bg-gray-200 text-gray-900 rounded-2xl px-4 py-3">
          {content}
        </div>
      </div>
    )
  }

  const blocks = splitIntoBlocks(content)

  return (
    <div className="flex flex-col gap-2 items-start max-w-[85%]">
      {scope && (
        <div>
          <ScopeBadge scope={scope} />
        </div>
      )}

      {blocks.map((block, i) => {
        const declined = isDeclinedBlock(block.body)
        return (
          <div
            key={i}
            className={`rounded-2xl px-4 py-3 ${
              declined ? 'bg-gray-50 border border-gray-200 text-gray-500' : 'bg-gray-100 text-gray-900'
            }`}
          >
            {block.subQuestion && (
              <p className="text-xs font-medium text-gray-500 mb-1">
                On "{block.subQuestion}":
              </p>
            )}
            <p className="whitespace-pre-wrap">{block.body}</p>
          </div>
        )
      })}

      {citations && citations.length > 0 && (
        <div className="flex flex-wrap gap-2 mt-1">
          {citations.map((c, i) => (
            <CitationChip key={i} actName={c.act_name} sectionNumber={c.section_number} />
          ))}
        </div>
      )}
    </div>
  )
}