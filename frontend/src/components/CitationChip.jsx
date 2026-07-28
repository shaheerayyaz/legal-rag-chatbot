export default function CitationChip({ actName, sectionNumber }) {
  return (
    <div className="inline-block px-3 py-1.5 bg-blue-50 text-blue-900 text-xs rounded-md border border-blue-100">
      {actName} — Sec {sectionNumber}
    </div>
  )
}