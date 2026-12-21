<script setup lang="ts">
import { ArrowRight, MessagesSquare, UsersRound, FileCheck2, PackageCheck, ChevronRight, CalendarDays, Check } from 'lucide-vue-next'
import homeArt from './assets/home.webp'
import { inJourney, journey } from './journey'

const steps = [
  { icon: MessagesSquare, title: '필요한 기능 정리', text: '상담에서 설명한 내용을 공고 초안으로 정리합니다.' },
  { icon: UsersRound, title: '개발자와 제안 확인', text: '작업 경험과 제안 범위를 보고 개발자를 선택합니다.' },
  { icon: FileCheck2, title: '범위와 일정 합의', text: '서로 동의한 작업 범위와 변경 조건을 기록합니다.' },
  { icon: PackageCheck, title: '완성된 결과 확인', text: '계약 기준으로 검수하고 지급 내역을 확인합니다.' },
]
</script>

<template>
  <section class="home-hero">
    <div class="wrap hero-grid">
      <div class="hero-writing">
        <p class="hero-kicker"><span></span> {{ inJourney ? '소규모 IT 외주 계약·이행 관리' : '웹사이트 외주를 시작하는 곳' }}</p>
        <h1 v-if="inJourney">외주 계약부터 납품까지,<br>같은 기준으로 확인해요.</h1>
        <h1 v-else>매장에 필요한 웹사이트,<br>무엇부터 맡길지 같이 정리해요.</h1>
        <p class="hero-description">{{ inJourney ? '의뢰인과 개발자가 합의한 범위를 기록하고, 새 요청과 납품 결과를 그 계약에 맞춰 함께 확인합니다.' : '만들고 싶은 기능을 이야기해 보세요. 딸깍에서 개발자를 찾고, 합의한 범위대로 결과물을 확인할 수 있어요.' }}</p>
        <div class="hero-actions">
          <RouterLink v-if="journey.role === 'owner'" class="button primary" to="/consult"><MessagesSquare :size="20" /> AI와 의뢰 시작 <ArrowRight :size="18" /></RouterLink>
          <RouterLink v-if="inJourney" class="button outline" to="/browse">공고 둘러보기</RouterLink>
        </div>
      </div>
      <figure class="hero-photo">
        <img :src="homeArt" alt="작은 레스토랑을 운영하는 가상의 사장님이 매장에서 노트북을 확인하는 모습" width="640" height="398" fetchpriority="high">
        <figcaption>
          <span class="story-icon"><CalendarDays :size="19" /></span>
          <span><b>레스토랑 메뉴·예약 웹사이트</b><small>메뉴 소개와 전화 예약을 온라인으로 옮긴 시연 사례</small></span>
          <RouterLink to="/consult" aria-label="레스토랑 시연 상담 시작"><ChevronRight :size="19" /></RouterLink>
        </figcaption>
      </figure>
    </div>
  </section>
  <section class="wrap home-steps" aria-labelledby="home-steps-title">
    <div class="section-heading"><h2 id="home-steps-title">외주는 이렇게 진행돼요</h2></div>
    <ol class="steps-grid">
      <li v-for="step in steps" :key="step.title">
        <span class="step-icon"><component :is="step.icon" :size="23" /></span>
        <h3>{{ step.title }}</h3><p>{{ step.text }}</p>
      </li>
    </ol>
    <div class="home-note"><Check :size="17" /> 계약과 변경 내용은 양쪽이 확인하고 동의한 뒤 기록합니다.</div>
  </section>
</template>
