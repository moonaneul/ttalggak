<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { notifications, readNotification, errorMessage, type Notice } from '../policy-api'
const rows = ref<Notice[]>([]), cursor = ref<string | null>(null), busy = ref(false), error = ref('')
const title = (row: Notice) => row.eventKey.startsWith('NEGOTIATION_CLOSED:') ? '상대방이 계약 협의를 종료했어요' : row.eventKey.startsWith('POSTING_REVISED:') ? '지원한 공고의 조건이 변경되었어요' : row.eventKey.startsWith('POSTING_CANCELED:') ? '지원한 공고의 모집이 취소되었어요' : '새로운 안내가 도착했어요'
const date = (value: string) => new Date(value).toLocaleString('ko-KR')
async function load(more = false) { if (busy.value) return; busy.value = true; error.value = ''; try { const page = await notifications(more ? cursor.value ?? undefined : undefined); rows.value = more ? [...rows.value, ...page.items] : page.items; cursor.value = page.nextCursor } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
async function read(row: Notice) { if (busy.value) return; busy.value = true; error.value = ''; try { await readNotification(row.id); row.readAt = new Date().toISOString() } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
onMounted(() => load())
</script>
<template>
  <div class="page-head"><div><p class="eyebrow">놓치지 않도록</p><h1>내 알림</h1><p class="muted">공고 변경과 모집 취소, 협의 종료 소식을 확인하세요.</p></div><button :disabled="busy" @click="load()">새로고침</button></div>
  <p v-if="error" role="alert" class="error">{{ error }}</p><p v-if="busy" role="status">알림을 확인하는 중…</p>
  <section v-if="!busy && !rows.length" class="panel empty"><h2>새로운 알림이 없어요</h2><p class="muted">지원한 공고에 변경 사항이 생기면 이곳에서 알려드려요.</p></section>
  <ul class="notice-list"><li v-for="row in rows" :key="row.id" class="panel notice" :class="{ unread: !row.readAt }"><span class="notice-dot" aria-hidden="true"></span><div><span class="badge">{{ row.readAt ? '확인함' : '새 알림' }}</span><h2>{{ title(row) }}</h2><p class="muted">{{ date(row.createdAt) }}</p><RouterLink v-if="row.targetKind === 'POSTING' && row.targetId" :to="{ name: 'posting-detail', params: { id: row.targetId }, query: { from: 'notifications' } }" class="text-link" @click="read(row)">공고 내용 확인</RouterLink><RouterLink v-else-if="row.eventKey.startsWith('NEGOTIATION_CLOSED:')" to="/home?phase=NEGOTIATION_CLOSED" class="text-link" @click="read(row)">종료된 협의 목록 보기</RouterLink></div><button v-if="!row.readAt" :disabled="busy" @click="read(row)">읽음 처리</button></li></ul>
  <button v-if="cursor" :disabled="busy" @click="load(true)">알림 더 보기</button>
</template>
