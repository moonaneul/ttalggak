import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

const source = await readFile(new URL('../src/team/document-policy.ts', import.meta.url), 'utf8')
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const { fileProblem, maxBytes } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'))
const problem = (body, name = '요구사항.txt', type = 'text/plain') => fileProblem(new File([body], name, { type }))
assert.equal(await problem('abcdefgh'), '')
assert.equal(await problem('한글 문서', '문서.TXT', ''), '')
assert.equal(await problem('a'.repeat(maxBytes)), '')
assert.ok(await problem('a'.repeat(maxBytes + 1)))
assert.ok(await problem('1234567'))
assert.ok(await problem('        '))
assert.ok(await problem('hello\u0000world'))
assert.ok(await problem(new Uint8Array(12).fill(255)))
assert.ok(await problem('12345678', 'a.txt', 'image/png'))
assert.ok(await problem('12345678', 'a.exe'))
assert.ok(await problem('12345678', 'a.pdf', 'application/pdf'))
const pdf = '%PDF-1.4\n1 0 obj\n<<>>\nendobj\nxref\nstartxref\n29\n%%EOF\n'
assert.equal(await problem(pdf, 'a.PDF', 'application/octet-stream'), '')
assert.ok(await problem(pdf))
console.log('PASS upload size boundaries, MIME, extension, UTF-8 and PDF checks')
