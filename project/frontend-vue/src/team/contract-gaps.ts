import type { ScopeItem } from './contract-intelligence-view'
import type { Finding, Terms, TermKey } from './contract-review-edits'

type Rule = {
  topic: Extract<Finding['topic'], 'GAP_PRIVACY'|'GAP_COST'|'GAP_MIGRATION'|'GAP_OPERATIONS'>
  label: string
  field: TermKey
  subject: RegExp
  action: RegExp
  covered: RegExp
  question: string
  addition: string
}

const rules: Rule[] = [
  {
    topic:'GAP_PRIVACY', label:'개인정보 보호', field:'sourceCodeClause',
    subject:/개인정보|이름|성명|전화번호|연락처|이메일|휴대폰번호|생년월일|주소록|예약자명|고객명|환자명/,
    action:/받|수집|입력|조회|저장|명단|표시|확인|전송|접수|기록|등록|관리|가져오|열람|보관/,
    covered:/(?:개인정보|이용자정보|실제데이터|실제자료|고객정보|연락처|명단).{0,60}(?:가상|사용하지|접근|폐기|반환|삭제|파기|보관기간)|가상데이터만/,
    question:'개발과 테스트에 실제 이용자 정보가 필요한가요?',
    addition:'개발과 테스트에는 가상 데이터를 사용한다. 실제 이용자 정보가 필요하면 사용 전에 양측이 목적, 접근 권한, 보관 기간과 삭제 방법을 서면으로 정한다.',
  },
  {
    topic:'GAP_COST', label:'외부 서비스 비용', field:'additionalCosts',
    subject:/외부API|지도API|간편결제|온라인결제|카드결제|유료API|결제대행|결제모듈|문자|알림톡|SMS|클라우드|외부서비스|유료서비스|PG사/i,
    action:/연동|도입|발송|전송|요청|호출|사용|지원|이용|구축|배포|연결/,
    covered:/(?:API|외부서비스|유료서비스|문자|수수료|결제대행|클라우드|사용료|이용료).{0,55}(?:부담|청구|포함|승인|없음|무료|협의|합의)/i,
    question:'외부 서비스 이용료가 발생하면 누가 부담하나요?',
    addition:'외부 서비스 이용료가 발생하는 경우 이용 전에 양측이 예상 비용과 부담 주체를 서면으로 합의한다.',
  },
  {
    topic:'GAP_MIGRATION', label:'기존 데이터 이전', field:'sourceCodeClause',
    subject:/데이터|자료|기존.{0,12}(?:목록|내역|기록|정보|명단)|엑셀|CSV|DB/i,
    action:/이관|마이그레이션|옮기|옮겨|가져오|가져와|(?:자료|데이터|DB|기록|정보|목록|내역|명단)(?:를|을)?이전/i,
    covered:/(?:이관|이전대상|데이터이전|마이그레이션).{0,60}(?:백업|복구|검증|대조|합의)/,
    question:'어떤 데이터를 옮기고 누락 여부를 어떻게 확인할까요?',
    addition:'데이터 이관 전에 대상과 백업 담당자를 합의하고, 이관 후 양측은 원본과 결과를 대조하여 누락 여부를 확인한다.',
  },
  {
    topic:'GAP_OPERATIONS', label:'배포 후 운영', field:'defectSupportClause',
    subject:/운영서버|서버|클라우드|호스팅|서비스운영|유지보수|모니터링/,
    action:/배포|상시|운영대행|장애대응|모니터링|유지보수지원|정기점검/,
    covered:/(?:배포후|운영담당|서버운영|운영범위|장애대응|유지보수).{0,55}(?:담당|주체|지원|별도|합의|제외|책임)/,
    question:'배포 후 서버 점검과 장애 대응은 누가 맡나요?',
    addition:'배포 후 서버 운영 담당자와 장애 대응 범위를 인수 전에 정한다. 정기 운영 업무와 계약상 오류 수정은 구분한다.',
  },
]

const compact = (s:string) => s.replace(/\s+/g,'')
const negative = /미수집|수집안|저장안|받지않|필요하지않|빼고|제외|미포함|불필요|하지않|하지말|하지못|하지마|사용안|없는|없이|없음|미정|나중에|보류|필요없|불가|금지|않습니다|않는다|안(?:받|하|쓰|저장|사용|함)|가상데이터만|익명으로/
const sentences = (s:string) => s.split(/[.!?。;\n]/).map(compact).filter(Boolean)

// Check the current included scope first. Older briefs may only clarify a matching item.
export function gapFindings(items:ScopeItem[], terms:Terms, brief:string): Finding[] {
  const included = items.filter(i=>i.scopeType==='INCLUDED')
  const agreed = Object.values(terms).flatMap(sentences)
  const coveredText = [...agreed,...included.flatMap(i=>sentences(i.text))]
  const result: Finding[] = []
  for (const r of rules) {
    if (coveredText.some(s=>r.covered.test(s)) ||
        agreed.some(s=>r.subject.test(s) && negative.test(s)) ||
        Object.values(terms).some(s=>compact(s).includes(compact(r.addition)))) continue
    const matches = (s:string)=>{
      const content = r.topic==='GAP_PRIVACY'
        ? s.replace(/(?:상품|제품|게임|강의|수업|카테고리|프로젝트|파일|폴더|서비스|회사|브랜드|매장|동물|반려동물)(?:의)?이름/g,'')
        : s
      return r.subject.test(content) && r.action.test(content) && !negative.test(content)
    }
    const conflicting = items.some(i=>i.scopeType!=='INCLUDED' && r.subject.test(compact(i.title+i.text)))
    const item = included.find(i=>{
      const title=compact(i.title)
      if (negative.test(title)) return false
      const current=sentences(i.text)
      if (current.some(s=>negative.test(s) && r.subject.test(title+s))) return false
      if (current.some(s=>matches(title+s)) || matches(title)) return true
      if (i.changed || conflicting || current.some(s=>negative.test(s))) return false
      return title.length>=4 && sentences(brief).some(s=>s.includes(title) && matches(s))
    })
    if (!item) continue
    result.push({topic:r.topic,label:r.label,priority:true,question:r.question,
      context:'‘'+item.title+'’ '+({
        GAP_PRIVACY:'작업에서 이용자 정보를 다룰 수 있어요. 테스트에 쓸 자료와 삭제 방법을 정해 두세요.',
        GAP_COST:'작업에 외부 서비스 이용료가 생길 수 있어요. 비용이 발생하기 전에 기준을 정해 두세요.',
        GAP_MIGRATION:'작업에서 기존 자료가 빠지지 않도록 이전 전후에 확인할 기준이 필요해요.',
        GAP_OPERATIONS:'작업에서 배포 후 운영과 무상 오류 수정을 구분해 두면 지원 범위가 분명해져요.',
      })[r.topic],
      edit:{field:r.field,addition:r.addition,selected:false}})
  }
  return result
}
