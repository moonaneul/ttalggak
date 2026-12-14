import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'

export async function captureRelease(page, name, focus) {
  const destination = process.env.DL_RELEASE_CAPTURES
  if (!destination) return
  if (focus) await focus.scrollIntoViewIfNeeded()
  await mkdir(destination, { recursive: true })
  await page.screenshot({ path: join(destination, name + '.png'), animations: 'disabled' })
}
