package com.ssafy.scope.matching;
import java.util.*;
import com.ssafy.scope.auth.*;import com.ssafy.scope.profile.*;import com.ssafy.scope.posting.*;import com.ssafy.scope.draft.*;import com.ssafy.scope.consultation.ConsultationMapper;import com.ssafy.scope.common.ApiException;
import org.springframework.beans.factory.annotation.Value;import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;
@Component @Profile("db")
public class RecommendationInputBuilder {
    public record Experience(String experience_id,String title,List<String> implemented_features,String source_id) {}
    public record Candidate(String member_id,long profile_revision,List<String> skills,List<Experience> experiences) {}
    public record Payload(PostingAiScopeBuilder.Scope posting,List<Candidate> candidates) {}
    public record Request(String schema_version,String request_id,String task,ConsultationInputBuilder.Context context,Payload payload,List<ConsultationInputBuilder.Source> sources,ConsultationInputBuilder.Restrictions restrictions) {}
    public record CandidateGuard(long memberId,long profileId,long profileVersion,long authVersion) {}
    public record Prepared(Request request,byte[] bytes,String hash,List<CandidateGuard> candidates,int eligibleCount,boolean coverageLimited) {}
    private final ProfileMapper profiles;private final MemberMapper members;private final MatchingMapper matching;private final RecommendationMapper runs;private final ConsultationMapper consents;private final ProfilePolicy policy;private final PostingAiScopeBuilder postings;private final DraftHash hashes;private final JsonMapper json;private final int limit;
    public RecommendationInputBuilder(ProfileMapper profiles,MemberMapper members,MatchingMapper matching,RecommendationMapper runs,ConsultationMapper consents,ProfilePolicy policy,PostingAiScopeBuilder postings,DraftHash hashes,JsonMapper json,@Value("${app.ai.recommend-candidate-limit:20}")int limit){this.profiles=profiles;this.members=members;this.matching=matching;this.runs=runs;this.consents=consents;this.policy=policy;this.postings=postings;this.hashes=hashes;this.json=json;this.limit=limit;if(limit<1||limit>50)throw new IllegalArgumentException("Candidate limit must be 1..50");}
    public boolean eligible(long id,Long version,Long authVersion){
        var m=members.findPublic(id);var p=profiles.findVisible(id);if(m==null||p==null||!m.accountType().equals("USER")||!m.status().equals("ACTIVE")||!p.isPublic()||!p.matchingOptIn()||!p.availableForNewWork()||p.isRestricted()||(version!=null&&p.rowVersion()!=version)||(authVersion!=null&&m.authVersion()!=authVersion))return false;
        return consent(id,"AI_RECOMMENDATION",ProfilePolicy.RECOMMEND)&&consent(id,"PROFILE_PUBLIC",ProfilePolicy.PUBLIC);
    }
    private boolean consent(long id,String purpose,String text){var c=consents.latestConsent(id,purpose);return c!=null&&c.granted()&&c.policyVersion().equals(ProfilePolicy.VERSION)&&c.contentHash().equals(policy.hash(text));}
    public Prepared prepare(MatchingMapper.Posting posting,String requestId){
        var basis=postings.prepare(posting.id());var sourceList=new ArrayList<>(basis.sources());var candidates=new ArrayList<Candidate>();var guards=new ArrayList<CandidateGuard>();var ranked=rank(posting,basis.posting());int total=ranked.size();
        Request request=make(requestId,basis,candidates,sourceList);byte[] bytes=json.writeValueAsBytes(request);
        for(var match:ranked){
            if(candidates.size()>=limit)break;
            long id=match.id;
            if(!eligible(id,null,null))continue;var p=profiles.find(id);var m=members.findPublic(id);var skills=profiles.skills(p.id()).stream().map(ProfileMapper.SkillRow::code).toList();var extra=new ArrayList<ConsultationInputBuilder.Source>();
            extra.add(source("profile-"+id,p.rowVersion(),json.writeValueAsString(Map.of("headline",p.headline(),"field",p.field(),"skills",skills))));
            var all=profiles.experiences(p.id());var experiences=new ArrayList<Experience>();
            for(var e:all.stream().sorted(Comparator.<ProfileMapper.ExperienceRow>comparingDouble(
                    e -> match.scores.getOrDefault(e.id(),0d)).reversed().thenComparing(
                    Comparator.comparingLong(ProfileMapper.ExperienceRow::id).reversed())).limit(3).toList()){
                String sid="experience-"+e.id()+"-v"+e.rowVersion();extra.add(source(sid,p.rowVersion(),e.summary()));experiences.add(new Experience(Long.toString(e.id()),e.title(),List.of(e.summary()),sid));
            }
            var nextCandidates=new ArrayList<>(candidates);nextCandidates.add(new Candidate(Long.toString(id),p.rowVersion(),skills,List.copyOf(experiences)));var nextSources=new ArrayList<>(sourceList);nextSources.addAll(extra);var next=make(requestId,basis,nextCandidates,nextSources);byte[] nextBytes=json.writeValueAsBytes(next);
            if(nextBytes.length>262144||nextSources.size()>100)continue;candidates=nextCandidates;sourceList=nextSources;request=next;bytes=nextBytes;guards.add(new CandidateGuard(id,p.id(),p.rowVersion(),m.authVersion()));
        }
        if(candidates.isEmpty())throw new ApiException(409,"NO_ELIGIBLE_CANDIDATES","현재 추천 참여 조건을 충족하는 개발자가 없습니다.");
        return new Prepared(request,bytes,hashes.shaBytes(bytes),List.copyOf(guards),total,total>candidates.size());
    }
    // Search public, current-consent rows in bounded pages. Keep only scores, never raw profiles.
    private static final class Match {
        final long id;
        final Map<Long,Double> scores=new HashMap<>();
        double best;
        Match(long id){this.id=id;}
    }
    // Signals may improve retrieval, but never constitute evidence.
    private record Concept(String name, java.util.regex.Pattern subject, java.util.regex.Pattern action) {
        Concept(String name, String subject, String action) {
            this(name,java.util.regex.Pattern.compile(subject),java.util.regex.Pattern.compile(action));
        }
    }
    private static final List<Concept> concepts=List.of(
        new Concept("입출고","재고|자재|창고|물품|물건|비품|부품|수불|입고|출고","입출고|수불|입고|출고|들어오|들어온|들어가|나간|나가|들인|반출|반입"),
        new Concept("담당배정","담당|작업|수리|업무|사람|인력|직원|기사|일감","배정|지정|배분|할당|분배|맡기|붙여"),
        new Concept("일정예약","시간|일정|날짜|방문|수업|자리","예약|잡고|잡을|잡아|선점"),
        new Concept("주문취소","주문|구매|결제|발송","취소|철회|무르|무를|돌리"),
        new Concept("가입승인","가입|신규 회원|멤버","승인|심사|허용|받아들"),
        new Concept("교육신청","강좌|수강|교육|강의|과목","신청|접수|등록"),
        new Concept("배송주소","배송|받을|수령|배달|배송지","변경|수정|바꾸|바꿔"),
        new Concept("매출집계","매출|판매액|팔렸|판매 금액","합계|집계|모아|총액|합산"),
        new Concept("대출연장","대출|빌린|빌려|대여","연장|늘려|늘리|더 오래"),
        new Concept("이용정지","회원권|멤버십|이용권|구독","정지|멈추|멈춰|중지"),
        new Concept("장비대여","장비|기기|공구","대여|빌리|빌려"),
        new Concept("반납알림","반납|대여","알림|통보|안내|알려")
    );
    private static Set<String> terms(String text){
        Set<String> result=new HashSet<>();
        for(String word:text.toLowerCase(Locale.ROOT).split("[^가-힣a-z0-9]+")){
            if(word.isBlank()) continue;
            result.add(word);
            for(int i=0;i+1<word.length();i++)result.add(word.substring(i,i+2));
        }
        for (var concept:concepts)
            if(concept.subject.matcher(text).find() && concept.action.matcher(text).find())
                result.add("@"+concept.name);
        return result;
    }
    private List<Match> rank(MatchingMapper.Posting posting,PostingAiScopeBuilder.Scope scope){
        long start=System.nanoTime(), after=0;
        var queries=scope.items().stream().filter(i->"KNOWN".equals(i.state()))
            .map(i->terms(i.title()+" "+i.text())).toList();
        Map<Long,Match> pool=new HashMap<>();
        while(true){
            var page=matching.searchPage(posting.id(),posting.ownerId(),after,ProfilePolicy.VERSION,
                    policy.hash(ProfilePolicy.PUBLIC),policy.hash(ProfilePolicy.RECOMMEND));
            if(page.isEmpty())break;
            for(var row:page){
                after=row.profileId();
                var match=pool.computeIfAbsent(row.memberId(),Match::new);
                if(row.experienceId()==null)continue;
                var title=terms(row.title());
                var words=terms(row.summary());
                var skills=terms(Objects.toString(row.skills(),""));
                double best=0;
                for(var query:queries){
                    double score=0;
                    for(String term:query){
                        boolean primary=title.contains(term);
                        if (term.startsWith("@")) {
                            if(primary || words.contains(term)) score+=primary?16:9;
                        } else if(primary) score+=3;
                        else if(words.contains(term)) score+=0.55;
                        else if(skills.contains(term)) score+=0.2;
                    }
                    best=Math.max(best,score/Math.max(1,query.size()));
                }
                match.scores.put(row.experienceId(),best);
                match.best=Math.max(best,match.best);
            }
        }
        var result=pool.values().stream().sorted(Comparator.<Match>comparingDouble(x->x.best).reversed()
                .thenComparingLong(x->x.id)).toList();
        org.slf4j.LoggerFactory.getLogger(getClass()).info("recommend scanned={} searchUs={}",result.size(),(System.nanoTime()-start)/1000);
        return result;
    }
    private Request make(String id,PostingAiScopeBuilder.Basis basis,List<Candidate> candidates,List<ConsultationInputBuilder.Source> sources){return new Request(ConsultationInputBuilder.VERSION,id,"RECOMMEND",basis.context(),new Payload(basis.posting(),List.copyOf(candidates)),List.copyOf(sources),new ConsultationInputBuilder.Restrictions(true,true,false));}
    private ConsultationInputBuilder.Source source(String id,long version,String text){if(text.codePointCount(0,text.length())>4000)throw new ApiException(413,"AI_INPUT_TOO_LARGE","추천 근거가 너무 큽니다.");return new ConsultationInputBuilder.Source(id,"PROFILE","CANDIDATE_UNCONFIRMED",version,hashes.sha(text),text,null,0,text.codePointCount(0,text.length()));}
}
