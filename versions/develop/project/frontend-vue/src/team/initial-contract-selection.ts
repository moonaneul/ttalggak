import type { ContractItem, InitialDraft } from './intake-api'
import type { Application, Posting, Selection, Thread } from './recruitment'

/** Preview the same full-set replacement used by Java's clarification application. */
export function planInitialSelection(
  app: Application, draft: InitialDraft, replies: Thread[], choices: Record<string, string>, posting?: Posting,
) {
  const optionsByItem = new Map<string, Thread[]>()
  for (const thread of replies) {
    if (!thread.basisCurrent || thread.status !== 'ANSWERED' || !thread.latestReply) continue
    const options = optionsByItem.get(thread.itemId) ?? []
    options.push(thread)
    optionsByItem.set(thread.itemId, options)
  }
  const originalItems = new Map(posting?.postingRevisionId === app.postingRevisionId
    ? posting.items.map(item => [item.itemId, item]) : [])
  const answers = new Map(app.answers.map(answer => [answer.itemId, answer]))
  const selections: Selection[] = []
  let amount = BigInt(app.quoteAmountWon)
  let days = BigInt(app.durationDays)
  const rows = draft.items.map((item: ContractItem) => {
    const options = optionsByItem.get(item.postingItemId ?? '') ?? []
    const chosenId = choices[item.requirementId] ?? item.replyId ?? ''
    const chosen = options.find(thread => thread.latestReply?.replyId === chosenId)
    const original = originalItems.get(item.postingItemId ?? '')
    const answer = answers.get(item.postingItemId ?? '')
    const invalid = Boolean(chosenId && (!chosen?.latestReply || original?.state === 'EXCLUDED'))
    if (chosen?.latestReply && !invalid) {
      const reply = chosen.latestReply
      selections.push({ replyId: reply.replyId, expectedThreadVersion: chosen.rowVersion,
        finalText: reply.proposedTerm, scopeType: 'INCLUDED' })
      amount += BigInt(reply.additionalAmountWon)
      days += BigInt(reply.additionalDays)
    }
    const changed = chosenId !== (item.replyId ?? '')
    const originalScope = original && answer
      ? original.state === 'EXCLUDED' || answer.state === 'EXCLUDED' ? 'EXCLUDED'
        : original.state === 'KNOWN' && answer.state === 'INCLUDED' ? 'INCLUDED' : 'DEFERRED'
      : undefined
    return { item, options, chosenId, chosen, answer, invalid, changed, original,
      afterText: chosen?.latestReply?.proposedTerm ?? (changed && original
        ? original.text.trim() || `${original.title} (조건 미정)` : changed ? null : item.text),
      afterScope: chosen ? 'INCLUDED' : changed ? originalScope : item.scopeType,
    }
  })
  const overLimit = amount > 999999999999999n || days > 2147483647n || selections.length > 50
  return {
    rows, selections, changed: rows.some(row => row.changed),
    valid: !overLimit && !rows.some(row => row.invalid), overLimit,
    amountWon: overLimit ? null : Number(amount), durationDays: overLimit ? null : Number(days),
  }
}
