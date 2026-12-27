import type { Agreement } from './change-api'

// Keep the submitted words intact. This is a reading aid, never a contract classification.
export function requestParts(text: string) {
  return text.split(/(?:\r?\n)+|(?<=[.!?。])\s+|(?<=하고|하고서|하고,|해주고|해 주고|하시고|주세요,)\s+|\s+(?=그리고\s)/u)
    .map(part => part.trim()).filter(Boolean)
}

export function linkedParts(text: string, agreement: Agreement, linked: string[]) {
  const parts = requestParts(text)
  if (parts.length < 2) return []
  const items = agreement.contract.items.filter(item => linked.includes(item.requirementId))
  return parts.map(part => ({
    part,
    items: items.filter(item => {
      const title = (item.title ?? item.name ?? '').trim()
      return title.length >= 2 && part.includes(title)
    }),
  }))
}
