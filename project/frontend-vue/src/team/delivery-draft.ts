import type { Delivery, DeliveryInput, DeliveryCheckInput } from './change-api'

export type DeliveryForm = Omit<DeliveryInput, 'checks'> & {
  checks: (DeliveryCheckInput & { verification: NonNullable<DeliveryCheckInput['verification']> })[]
}

// Saved evidence refers to database IDs. The editor sends positions in its own ordered list.
export function editDeliveryDraft(source: Delivery, criteria: string[]): DeliveryForm | null {
  if (source.status !== 'DRAFT' || !source.basisCurrent) return null
  const indices = new Map(source.artifacts.map((a, i) => [a.artifactId, i]))
  const checks: DeliveryForm['checks'] = []
  const corrections: DeliveryForm['corrections'] = []
  if (source.checks.length !== criteria.length) return null
  for (const criterionId of criteria) {
    const check = source.checks.find(c => c.criterionId === criterionId)
    if (!check) return null
    const evidenceArtifactIndices: number[] = []
    for (const id of check.verification?.evidenceArtifactIds ?? []) {
      const index = indices.get(id)
      if (index === undefined) return null
      evidenceArtifactIndices.push(index)
    }
    checks.push({
      criterionId, result: check.result, evidence: check.evidence,
      verification: {
        testEnvironment: check.verification?.testEnvironment ?? '',
        testInput: check.verification?.testInput ?? '',
        evidenceArtifactIndices,
      },
    })
  }
  for (const { criterionId, workRequestId, correctionText, verificationText, artifactId } of source.corrections) {
    const evidenceArtifactIndex = artifactId == null ? null : indices.get(artifactId)
    if (evidenceArtifactIndex === undefined) return null
    corrections.push({ criterionId, workRequestId, correctionText, verificationText, evidenceArtifactIndex })
  }
  return {
    revisionId: source.revisionId, expectedEpoch: source.stateEpoch,
    previousDeliveryId: source.previousDeliveryId, releaseRef: source.releaseRef, notes: source.notes,
    artifacts: source.artifacts.map(({ label, url }) => ({ label, url })), checks, corrections,
  }
}
