const SCOPE_STYLES = {
  in_scope: { label: 'In scope', className: 'bg-green-100 text-green-800' },
  wrong_jurisdiction: { label: 'Wrong jurisdiction', className: 'bg-orange-100 text-orange-800' },
  not_legal: { label: 'Not covered', className: 'bg-gray-100 text-gray-600' },
  mixed: { label: 'Mixed scope', className: 'bg-blue-100 text-blue-800' },
}

export default function ScopeBadge({ scope }) {
  const style = SCOPE_STYLES[scope] || SCOPE_STYLES.not_legal

  return (
    <span className={`inline-block text-xs font-medium px-2 py-0.5 rounded-full ${style.className}`}>
      {style.label}
    </span>
  )
}