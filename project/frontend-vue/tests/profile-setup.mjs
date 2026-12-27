import assert from 'node:assert/strict'

// Match the actual enrollment order. Publication requires a skill and an experience.
export async function setupProfile(api, { headline, bio, isPublic, matchingOptIn, title, summary }) {
  const consentVersion = (await api('GET', '/developer-profile-policy')).version
  const { items } = await api('GET', '/skills?q=Java&limit=5')
  const { skillId } = items.find(row => row.name === 'Java')
  const base = { headline, bio, field: 'WEB', skills: [{ skillId }], availableForNewWork: true, consentVersion }
  const saved = await api('PUT', '/members/me/profile', {
    ...base, matchingOptIn: false, isPublic: false, expectedRowVersion: 0,
  })
  assert.equal(saved.isPublic, false)
  await api('POST', '/members/me/experiences', {
    expectedVersion: saved.rowVersion, title, roleName: '개발자', summary,
    startMonth: '2026-01', endMonth: null, ongoing: true, portfolioUrl: null,
  })
  const current = await api('GET', '/members/me/profile')
  assert.equal(current.rowVersion, saved.rowVersion + 1)
  const updated = await api('PUT', '/members/me/profile', {
    ...base, isPublic, matchingOptIn, expectedRowVersion: current.rowVersion,
  })
  assert.equal(updated.isPublic, isPublic)
  assert.equal(updated.matchingOptIn, matchingOptIn)
}
