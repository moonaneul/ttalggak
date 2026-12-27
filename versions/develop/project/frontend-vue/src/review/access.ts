import { inJourney, journey, participant, stages, type Stage } from './journey'

export const hasPublishedPosting = () => inJourney && !!journey.posting
export const isPostingOwner = () => hasPublishedPosting() && journey.role === 'owner'
export const hasInvitations = () => hasPublishedPosting() && Object.keys(journey.invites).length > 0
export const canCompareOffers = () => isPostingOwner() && Object.keys(journey.offers).length > 0
export const canOpenProject = () => !!journey.candidate && participant()

// This policy controls the fictional actors in the demo. Team permissions are enforced by its API.
export function entryRedirect(path: string): string | undefined {
  if (path === '/developers') {
    if (!inJourney || !journey.posting) return '/consult'
    if (!isPostingOwner()) return '/browse'
  }
  if (!inJourney) return
  if (journey.role === 'developer' && (path === '/posting' || path === '/consult')) return '/browse'
  if (path === '/browse/posting' && !hasPublishedPosting()) return '/browse'
  if (path === '/offer' && !hasInvitations()) return isPostingOwner() ? '/posting' : '/browse'
  if (path === '/compare' && !canCompareOffers()) return hasInvitations() ? '/offer' : '/browse'
  const stage = stages.indexOf(path as Stage)
  if (stage >= stages.indexOf('/contract') && journey.unlocked >= stages.indexOf('/contract') && !canOpenProject()) {
    return isPostingOwner() ? '/posting' : '/browse'
  }
  if (stage > journey.unlocked) return journey.current === path ? '/' : journey.current
}
