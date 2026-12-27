// Derived from the saved posting revision. Suggestions are alternatives, never eligibility gates.
type Input = { title:string; brief:string; items:{ title:string; text:string; state:string }[] }
type Need = { name:string; options:string[]; explicit:boolean }
const known = ['Java','Spring Boot','MySQL','Vue','React','JavaScript','TypeScript','HTML','CSS','Python','FastAPI','PostgreSQL']
const normalize = (s:string) => s.toLowerCase().replace(/[\s_.-]/g,'').replace(/^(vue|react)js$/, '$1').replace(/^postgres$/, 'postgresql')
const signals: [string, RegExp, string[]][] = [
  ['화면', /화면|웹|사이트|모바일|대시보드|목록|표시|접수|입력|보여|볼 수|페이지|폼|시각화/, ['Vue','React','JavaScript','TypeScript']],
  ['서버', /서버|백엔드|API|연동|권한|주문|추천|로그인|예약|신청|검색|접수|집계|결제|자동화|조회|알림|정산|승인/i, ['Java','Spring Boot','Python','FastAPI']],
  ['데이터 저장', /저장|이력|데이터베이스|\bDB\b|기록|대기|회원|재고|예약|주문|신청|접수|정산|통계|중복|관리/i, ['MySQL','PostgreSQL']],
]
export function stackNeeds(input?: Input): Need[] {
  if (!input) return []
  const tasks = input.items.filter(i => i.state === 'KNOWN')
  const lines = [input.title, input.brief, ...tasks.map(i => i.title+' '+i.text)]
  const needs: Need[] = []
  const mentioned = new Set<string>()
  const excluded = new Set<string>()
  const tech = /\b(?:spring[ _-]?boot|javascript|typescript|java|mysql|vue(?:\.js)?|react(?:\.js)?|python|fastapi|postgres(?:ql)?|html|css)\b/gi
  const names = (s:string) => [...new Set((s.match(tech) ?? []).map(t => known.find(k => normalize(k) === normalize(t))!))]
  for (const item of input.items.filter(i => i.state === 'EXCLUDED')) {
    for (const t of names(item.title+' '+item.text)) excluded.add(t)
  }
  const clauses = lines.flatMap(line => line.split(/[\n!?;]|[.](?:\s|$)|대신|말고/)).filter(s => {
    if (!/제외|사용하지 않|필요 없|금지|빼고|없이|불필요/.test(s)) return true
    for (const t of names(s)) excluded.add(t)
    return false
  })
  for (const line of lines) for (const m of line.matchAll(/([a-zA-Z_.-]+(?: Boot)?)\s*(?:대신|말고)/gi))
    names(m[1]).forEach(t => excluded.add(t))
  for (const clause of clauses) {
    const skills = names(clause).filter(t => !excluded.has(t) && !mentioned.has(t))
    const groups: string[][] = []
    for (const skill of skills) {
      const previous = groups[groups.length-1]
      const tokens = Array.from(clause.matchAll(tech))
      const i = tokens.findIndex(m => normalize(m[0]) === normalize(skill))
      const before = tokens[i-1]
      const between = before ? clause.slice(before.index!+before[0].length,tokens[i].index) : ''
      if (previous && before && normalize(previous[previous.length-1]) === normalize(before[0]) && /^\s*(?:또는|혹은|or|\/)\s*$/i.test(between)) previous.push(skill)
      else groups.push([skill])
    }
    for (const options of groups) if (options.length) {
      options.forEach(t => mentioned.add(t))
      needs.push({name:options.join(' 또는 '), options, explicit:true})
    }
  }
  const text = clauses.join(' ')
  for (const [name, pattern, skills] of signals) {
    const options = skills.filter(s => !excluded.has(s))
    if (options.length && pattern.test(text) && !skills.some(t => mentioned.has(t)))
      needs.push({name, options, explicit:false})
  }
  return needs
}

export function scoreFit(total:number, direct:number, similar:number, needs:Need[], skills:string[], rating:number | null = null, relatedProjects?:number | null) {
  const have = new Set(skills.map(normalize))
  const tech = needs.map(n => ({...n, hit:n.options.find(t => have.has(normalize(t))) }))
  const hits = tech.filter(t => t.hit).length
  const rated = rating != null && Number.isFinite(rating) && rating >= 1 && rating <= 5
  // Normalize only the available components. Round once for display.
  const counted = relatedProjects != null && Number.isSafeInteger(relatedProjects) && relatedProjects >= 0
  const projectPoints = counted ? [0,3,5,7,9,10][Math.min(5,relatedProjects)] : null
  // Older Java versions expose no project count. Keep the portfolio budget at 40.
  const weight = 40 + (tech.length ? 50 : 0) + (rated ? 10 : 0)
  const work = total ? (counted ? 3 : 4) * (10 * direct + 7 * similar) / total + (projectPoints ?? 0) : 0
  const technology = tech.length ? 50 * hits / tech.length : 0
  const score = !total || (!direct && !similar) ? null
    : (work + technology + (rated ? 2 * rating : 0)) * 100 / weight
  return {percent: score === null ? null : Math.round(score), score, tech, hits, projectPoints}
}

// Only show extra precision when whole-number rounding hides a difference.
export function displayFit(score:number | null, scores:(number | null)[]) {
  if (score === null) return null
  const rounded = Math.round(score)
  return scores.some(other => other !== null && Math.round(other) === rounded &&
    other.toFixed(1) !== score.toFixed(1)) ? Number(score.toFixed(1)) : rounded
}

type Reviews = { averageRating?: number | null; ratingCount?: number; demoReviews?: {rating:number}[] }

export function cardRating(r:Reviews, demo:boolean) {
  const count = r.ratingCount ?? 0
  const average = r.averageRating
  if (count > 0 && average != null && Number.isFinite(average) && average >= 1 && average <= 5)
    return {value: average, label: '★ ' + average.toFixed(1) + ' / 5 · 후기 ' + count + '건'}
  const reviews = r.demoReviews
  if (demo && count === 0 && average == null && reviews?.length &&
      reviews.every(i => Number.isInteger(i.rating) && i.rating >= 1 && i.rating <= 5)) {
    const value = reviews.reduce((sum, i) => sum + i.rating, 0) / reviews.length
    return {value, label: '★ ' + value.toFixed(1) + ' / 5 · 시연 후기 ' + reviews.length + '건'}
  }
  return {value:null, label:count > 0 ? '평점 정보 없음' : '아직 후기가 없어요'}
}

export function sampleLabel(reviews?: {rating:number}[]) {
  const sample = cardRating({demoReviews:reviews}, true)
  return sample.value == null ? '' : sample.label
}
