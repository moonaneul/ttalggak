const aliases: Record<string, string> = {
  자바: 'Java', 자바스크립트: 'JavaScript', 타입스크립트: 'TypeScript', 파이썬: 'Python',
  리액트: 'React', 뷰: 'Vue', 스프링: 'Spring', 스프링부트: 'Spring Boot', 마이에스큐엘: 'MySQL',
  포스트그레스: 'PostgreSQL', 패스트에이피아이: 'FastAPI',
}
export function skillSearchTerm(value: string) { return aliases[value.replace(/\s/g, '')] ?? value.trim() }
