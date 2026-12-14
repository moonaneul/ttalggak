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
        var m=members.findPublic(id);var p=profiles.find(id);if(m==null||p==null||!m.accountType().equals("USER")||!m.status().equals("ACTIVE")||!p.isPublic()||!p.matchingOptIn()||!p.availableForNewWork()||p.isRestricted()||(version!=null&&p.rowVersion()!=version)||(authVersion!=null&&m.authVersion()!=authVersion))return false;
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
    private static Set<String> terms(String text){
        Set<String> result=new HashSet<>();
        for(String word:text.toLowerCase(Locale.ROOT).split("[^가-힣a-z0-9]+")){
            if(word.isBlank()) continue;
            result.add(word);
            for(int i=0;i+1<word.length();i++)result.add(word.substring(i,i+2));
        }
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
                var words=terms(row.title()+" "+row.summary());
                var skills=terms(Objects.toString(row.skills(),""));
                double best=0;
                for(var query:queries){
                    double score=0;
                    for(String term:query)score+=words.contains(term)?1:skills.contains(term)?0.2:0;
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
