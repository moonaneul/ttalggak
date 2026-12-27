package com.ssafy.scope.profile;

import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.*;
import java.net.URI;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.*;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import static com.ssafy.scope.profile.ProfileDtos.*;

@Service @Profile("db")
public class ProfileService {
    private final MemberMapper members;
    private final ProfileMapper profiles;
    private final IdempotentCommands commands;
    private final ProfilePolicy policy;
    public ProfileService(MemberMapper members,ProfileMapper profiles,IdempotentCommands commands,ProfilePolicy policy) {
        this.members=members; this.profiles=profiles; this.commands=commands; this.policy=policy;
    }
    private Member user(boolean lock) {
        var actor=SessionActor.current();
        Member m=lock?members.lock(actor.memberId()):members.findPublic(actor.memberId());
        if (m==null || m.authVersion()!=actor.authVersion() || !m.accountType().equals(actor.accountType()) ||
            !(m.status().equals("ACTIVE") || m.status().equals("RESTRICTED"))) throw ApiException.unauthorized();
        if (!m.accountType().equals("USER")) throw new ApiException(403,"ACTION_NOT_ALLOWED","일반 회원의 프로필 기능입니다.");
        return m;
    }
    @Transactional(readOnly=true)
    public SkillsView skills(String q,int limit) {
        user(false);
        if (q==null || q.length()>100 || limit<1 || limit>50) throw invalid("검색어는 100자 이내, 조회 수는 1~50으로 입력해 주세요.");
        return new SkillsView(profiles.searchSkills(searchPattern(q),limit).stream().map(this::skillView).toList());
    }
    @Transactional(readOnly=true)
    public DirectoryPage directory(String q, Long cursor, int limit) {
        user(false);
        if (q == null || q.length() > 100 || (cursor != null && cursor <= 0) || limit < 1 || limit > 50) {
            throw invalid("검색어, 페이지 위치, 조회 수를 확인해 주세요.");
        }
        var found = profiles.directory(searchPattern(q), cursor, limit + 1);
        var page = found.stream().limit(limit).toList();
        if (page.isEmpty()) return new DirectoryPage(List.of(), null);

        Map<Long, List<String>> skills = new HashMap<>();
        for (var skill : profiles.directorySkills(page.stream().map(ProfileMapper.DirectoryRow::id).toList())) {
            skills.computeIfAbsent(skill.profileId(), id -> new ArrayList<>()).add(skill.name());
        }
        var items = page.stream().map(row -> new DirectoryEntry(
            Long.toString(row.memberId()), row.nickname(), row.headline(), row.field(), row.availableForNewWork(),
            row.experienceCount(), skills.getOrDefault(row.id(), List.of())
        )).toList();
        return new DirectoryPage(items, found.size() > limit ? Long.toString(page.getLast().id()) : null);
    }

    private String searchPattern(String q) {
        return "%" + q.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%";
    }
    @Transactional(readOnly=true)
    public List<VisibleVersion> publicVersions(List<Long> ids) {
        user(false);
        // Up to five recommended developers plus the separately opened profile.
        if (ids==null || ids.isEmpty() || ids.size()>6 || ids.stream().anyMatch(id -> id==null || id<=0))
            throw invalid("조회할 프로필 번호를 확인해 주세요.");
        return profiles.visibleVersions(ids);
    }
    @Transactional(readOnly=true)
    public ProfileView mine() { return view(profiles.find(user(false).id())); }
    @Transactional(readOnly=true)
    public ProfileView visible(long memberId) {
        return visible(memberId, true);
    }
    @Transactional(readOnly=true)
    public ProfileView publicView(long memberId) {
        return visible(memberId, false);
    }
    private ProfileView visible(long memberId, boolean allowOwnerPreview) {
        Member caller=user(false);
        if (memberId<=0) throw invalid("회원 번호를 확인해 주세요.");
        if (allowOwnerPreview && memberId == caller.id()) return view(profiles.find(memberId));
        var profile = profiles.findVisible(memberId);
        if (profile == null) throw ApiException.hidden();
        return view(profile);
    }
    // Lock the existing member before looking up a possibly absent key or profile.
    // READ COMMITTED avoids locking the surrounding index gap for unrelated creators.
    @Transactional(isolation=Isolation.READ_COMMITTED)
    public ProfileView save(SaveProfile input,String key) {
        Member member=user(true);
        if (!ProfilePolicy.VERSION.equals(input.consentVersion())) throw new ApiException(409,"POLICY_CHANGED","현재 프로필 공개·추천 안내를 확인해 주세요.");
        if (member.status().equals("RESTRICTED") && (input.matchingOptIn() || input.availableForNewWork()))
            throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","거래 제한 중에는 추천 참여·신규 작업 가능 상태를 켤 수 없습니다.");
        return commands.run(member.id(),"PROFILE_SAVE",key,input,ProfileView.class,()->{
            var old=profiles.lock(member.id());
            VersionGuard.matches(old==null?0:old.rowVersion(),input.expectedRowVersion());
            if (old!=null && old.isRestricted() && (input.matchingOptIn() || input.availableForNewWork()))
                throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","현재 프로필은 새 매칭에 참여할 수 없습니다.");
            Set<Long> selected=new TreeSet<>();
            for (SkillChoice choice:input.skills()) {
                long id=positiveId(choice.skillId());
                if (!selected.add(id)) throw invalid("사용 기술을 중복 선택할 수 없습니다.");
                if (profiles.skill(id)==null) throw invalid("기술 검색 결과에 있는 항목을 선택해 주세요.");
            }
            // Member and profile locks also serialize experience edits with this publication.
            if (input.isPublic()) {
                if (selected.isEmpty()) throw invalid("공개하려면 사용 기술을 한 가지 이상 선택해 주세요.");
                if (old==null || profiles.experienceCount(old.id())==0)
                    throw invalid("먼저 프로필을 비공개로 저장하고 작업 경험을 한 건 이상 등록해 주세요.");
            }
            if (old==null) profiles.insert(member.id(),input);
            else if (profiles.update(old.id(),input)!=1) throw new ApiException(409,"STALE_REVISION","최신 프로필을 다시 불러와 주세요.");
            var saved=profiles.find(member.id());
            profiles.clearSkills(saved.id());
            selected.forEach(id->profiles.addSkill(saved.id(),id));
            if (old==null || old.isPublic()!=input.isPublic()) profiles.consent(member.id(),"PROFILE_PUBLIC",input.isPublic(),policy.hash(ProfilePolicy.PUBLIC));
            if (old==null || old.matchingOptIn()!=input.matchingOptIn()) profiles.consent(member.id(),"AI_RECOMMENDATION",input.matchingOptIn(),policy.hash(ProfilePolicy.RECOMMEND));
            return view(saved);
        });
    }
    @Transactional
    public ExperienceSaved add(SaveExperience input,String key) {
        Member member=user(true);
        return commands.run(member.id(),"EXPERIENCE_ADD",key,input,ExperienceSaved.class,()->{
            var profile=requiredProfile(member.id());
            VersionGuard.matches(profile.rowVersion(),input.expectedVersion());
            if (profiles.experienceCount(profile.id())>=100) throw invalid("작업 경험은 최대 100건까지 등록할 수 있습니다.");
            validateExperience(input);
            profiles.insertExperience(profile.id(),input,month(input.startMonth()),month(input.endMonth()));
            long id=profiles.lastInsertId();
            profiles.touch(profile.id());
            return new ExperienceSaved(experienceView(profiles.experience(profile.id(),id)),profiles.find(member.id()).rowVersion());
        });
    }
    @Transactional
    public ExperienceSaved change(long id,SaveExperience input,String key) {
        Member member=user(true);
        return commands.run(member.id(),"EXPERIENCE_EDIT",key,List.of(id,input),ExperienceSaved.class,()->{
            var profile=requiredProfile(member.id());var old=requiredExperience(profile.id(),id);
            VersionGuard.matches(old.rowVersion(),input.expectedVersion());validateExperience(input);
            if (profiles.updateExperience(profile.id(),id,input,month(input.startMonth()),month(input.endMonth()))!=1)
                throw new ApiException(409,"STALE_REVISION","최신 작업 경험을 다시 불러와 주세요.");
            profiles.touch(profile.id());
            return new ExperienceSaved(experienceView(profiles.experience(profile.id(),id)),profiles.find(member.id()).rowVersion());
        });
    }
    @Transactional
    public ExperienceDeleted remove(long id,long version,String key) {
        Member member=user(true);
        return commands.run(member.id(),"EXPERIENCE_DELETE",key,List.of(id,version),ExperienceDeleted.class,()->{
            var profile=requiredProfile(member.id());var old=requiredExperience(profile.id(),id);VersionGuard.matches(old.rowVersion(),version);
            if (profile.isPublic() && profiles.experienceCount(profile.id())<=1)
                throw invalid("마지막 작업 경험을 삭제하려면 프로필을 비공개로 바꾸거나 다른 경험을 먼저 등록해 주세요.");
            if (profiles.deleteExperience(profile.id(),id,version)!=1) throw new ApiException(409,"STALE_REVISION","최신 작업 경험을 다시 불러와 주세요.");
            profiles.touch(profile.id());return new ExperienceDeleted(Long.toString(id),true,profiles.find(member.id()).rowVersion());
        });
    }
    private ProfileMapper.ProfileRow requiredProfile(long member) {
        var profile=profiles.lock(member);
        if (profile==null) throw new ApiException(409,"PROFILE_REQUIRED","먼저 본인 프로필을 저장해 주세요.");
        return profile;
    }
    private ProfileMapper.ExperienceRow requiredExperience(long profile,long id) {
        if (id<=0) throw invalid("작업 경험 번호를 확인해 주세요.");
        var row=profiles.experience(profile,id);if(row==null)throw ApiException.hidden();return row;
    }
    private void validateExperience(SaveExperience input) {
        LocalDate start=month(input.startMonth()),end=month(input.endMonth());
        if (input.ongoing() && end!=null) throw invalid("진행 중인 작업에는 종료 월을 입력하지 마세요.");
        if (start!=null && end!=null && end.isBefore(start)) throw invalid("종료 월은 시작 월 이후여야 합니다.");
        String value=input.portfolioUrl();
        if (value!=null) {
            try {
                URI url=URI.create(value);
                if (!("http".equalsIgnoreCase(url.getScheme()) || "https".equalsIgnoreCase(url.getScheme())) || url.getHost()==null ||
                    url.getUserInfo()!=null || url.getPort()==0 || url.getPort()>65535) throw new IllegalArgumentException();
            } catch (IllegalArgumentException ex) { throw invalid("포트폴리오 주소는 http 또는 https 주소로 입력해 주세요."); }
        }
    }
    private LocalDate month(String text) {
        try { return text==null?null:YearMonth.parse(text).atDay(1); }
        catch (RuntimeException ex) { throw invalid("월은 YYYY-MM 형식으로 입력해 주세요."); }
    }
    private long positiveId(String value) {
        try { long id=Long.parseLong(value);if(id<=0)throw new NumberFormatException();return id; }
        catch (NumberFormatException ex) { throw invalid("기술 번호를 확인해 주세요."); }
    }
    private ProfileView view(ProfileMapper.ProfileRow p) {
        if (p==null) return null;
        return new ProfileView(Long.toString(p.memberId()),Long.toString(p.id()),p.headline(),p.bio(),p.field(),
            profiles.skills(p.id()).stream().map(this::skillView).toList(),p.matchingOptIn(),p.isPublic(),p.availableForNewWork(),p.rowVersion(),
            profiles.experiences(p.id()).stream().map(this::experienceView).toList());
    }
    private SkillView skillView(ProfileMapper.SkillRow s) { return new SkillView(Long.toString(s.id()),s.code(),s.name()); }
    private ExperienceView experienceView(ProfileMapper.ExperienceRow x) {
        return new ExperienceView(Long.toString(x.id()),x.title(),x.roleName(),x.summary(),
            x.startMonth()==null?null:YearMonth.from(x.startMonth()).toString(),x.endMonth()==null?null:YearMonth.from(x.endMonth()).toString(),x.isOngoing(),x.portfolioUrl(),x.rowVersion());
    }
    private ApiException invalid(String message) { return new ApiException(400,"VALIDATION_FAILED",message); }
}
