import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

const source = await readFile(new URL('../src/team/delivery-draft.ts', import.meta.url), 'utf8')
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const { editDeliveryDraft } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'))

const draft = {
  status: 'DRAFT', basisCurrent: true, revisionId: '3', previousDeliveryId: '7', stateEpoch: 12,
  notes: '검수 안내', releaseRef: '1.1',
  artifacts: ['51', '82'].map(artifactId => ({ artifactId, label: '자료 ' + artifactId, url: 'https://example.org/' + artifactId })),
  checks: [
    { criterionId: '12', result: 'NOT_RUN', evidence: '준비 중' },
    { criterionId: '10', result: 'PASS', evidence: '정상', verification: {
      testEnvironment: '모바일', testInput: '예약', evidenceArtifactIds: ['82', '51'],
    } },
  ],
  corrections: [{ criterionId: '10', workRequestId: '11', correctionText: '수정', verificationText: '확인', artifactId: '51' }],
}
const edit = input => editDeliveryDraft(input, ['10', '12'])
const form = edit(draft)
assert.equal(form.expectedEpoch, 12)
assert.equal(form.previousDeliveryId, '7')
assert.deepEqual(form.checks[0].verification.evidenceArtifactIndices, [1, 0])
assert.equal(form.checks[0].verification.testEnvironment, '모바일')
assert.equal(form.checks[1].result, 'NOT_RUN')
assert.equal(form.corrections[0].evidenceArtifactIndex, 0)
assert.deepEqual(Object.keys(form.artifacts[0]), ['label', 'url'])
form.artifacts[0].label = '변경'
assert.equal(draft.artifacts[0].label, '자료 51')
for (const changes of [
  { status: 'SUBMITTED' }, { basisCurrent: false }, { checks: [] }, { artifacts: [] },
  { corrections: [{ ...draft.corrections[0], artifactId: 'missing' }] },
]) assert.equal(edit({ ...draft, ...changes }), null)
console.log('PASS delivery draft edit, criterion order, references, private copy and stale basis')
