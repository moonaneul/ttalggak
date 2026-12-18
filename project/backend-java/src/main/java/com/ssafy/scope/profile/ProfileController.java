package com.ssafy.scope.profile;

import com.ssafy.scope.common.*;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.profile.ProfileDtos.*;

@RestController @Profile("db")
@RequestMapping("/api/v1")
public class ProfileController {
    private final ProfileService service;
    private final ProfilePolicy policy;
    public ProfileController(ProfileService service,ProfilePolicy policy) { this.service=service;this.policy=policy; }
    @GetMapping("/skills")
    public ApiResponse<SkillsView> skills(@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="20") int limit,HttpServletRequest r) { return ApiResponse.of(service.skills(q,limit),r); }
    @GetMapping("/developer-profile-policy")
    public ApiResponse<ProfilePolicy.View> policy(HttpServletRequest r) { return ApiResponse.of(policy.view(),r); }
    @GetMapping("/members/me/profile")
    public ApiResponse<ProfileView> mine(HttpServletRequest r) { return ApiResponse.of(service.mine(),r); }
    @PutMapping("/members/me/profile")
    public ApiResponse<ProfileView> save(@Valid @RequestBody SaveProfile input,@RequestHeader(value="Idempotency-Key",required=false) String key,HttpServletRequest r) { return ApiResponse.of(service.save(input,key),r); }
    @GetMapping("/developer-profile-versions")
    public ApiResponse<java.util.List<VisibleVersion>> versions(
            @RequestParam java.util.List<Long> ids, HttpServletRequest r) {
        return ApiResponse.of(service.publicVersions(ids),r);
    }
    @GetMapping("/developer-profiles")
    public ApiResponse<DirectoryPage> directory(@RequestParam(defaultValue = "") String q,
          @RequestParam(required = false) Long cursor, @RequestParam(defaultValue = "12") int limit,
          HttpServletRequest r) {
        return ApiResponse.of(service.directory(q, cursor, limit), r);
    }
    @GetMapping("/developer-profiles/{memberId}")
    public ApiResponse<ProfileView> visible(@PathVariable long memberId,HttpServletRequest r) { return ApiResponse.of(service.visible(memberId),r); }
    @PostMapping("/members/me/experiences")
    public ApiResponse<ExperienceSaved> add(@Valid @RequestBody SaveExperience input,@RequestHeader(value="Idempotency-Key",required=false) String key,HttpServletRequest r) { return ApiResponse.of(service.add(input,key),r); }
    @PatchMapping("/members/me/experiences/{experienceId}")
    public ApiResponse<ExperienceSaved> change(@PathVariable long experienceId,@Valid @RequestBody SaveExperience input,@RequestHeader(value="Idempotency-Key",required=false) String key,HttpServletRequest r) { return ApiResponse.of(service.change(experienceId,input,key),r); }
    @DeleteMapping("/members/me/experiences/{experienceId}")
    public ApiResponse<ExperienceDeleted> remove(@PathVariable long experienceId,@RequestHeader(value="If-Match",required=false) String version,@RequestHeader(value="Idempotency-Key",required=false) String key,HttpServletRequest r) { return ApiResponse.of(service.remove(experienceId,VersionGuard.ifMatch(version),key),r); }
}
