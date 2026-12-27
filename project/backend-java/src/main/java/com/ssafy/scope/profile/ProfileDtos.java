package com.ssafy.scope.profile;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

public final class ProfileDtos {
    private ProfileDtos() {}
    public record SkillChoice(@NotNull @Pattern(regexp="[1-9][0-9]{0,18}") String skillId) {}
    public record SaveProfile(
        @NotBlank @Size(max=120) String headline,
        @NotNull @Size(max=4000) String bio,
        @NotBlank @Size(max=40) String field,
        @NotNull @Size(max=50) List<@NotNull @Valid SkillChoice> skills,
        @NotNull Boolean matchingOptIn, @NotNull Boolean isPublic,
        @NotNull Boolean availableForNewWork, @NotNull @Min(0) Long expectedRowVersion,
        @NotBlank @Size(max=40) String consentVersion,
        @JsonInclude(JsonInclude.Include.NON_NULL) @Valid SaveExperience firstExperience) {}
    public record SaveExperience(
        @NotNull @Min(0) Long expectedVersion,
        @NotBlank @Size(max=160) String title,
        @NotBlank @Size(max=120) String roleName,
        @NotBlank @Size(max=4000) String summary,
        @Pattern(regexp="[1-9][0-9]{3}-(0[1-9]|1[0-2])") String startMonth,
        @Pattern(regexp="[1-9][0-9]{3}-(0[1-9]|1[0-2])") String endMonth,
        @NotNull Boolean ongoing, @Size(max=1000) String portfolioUrl) {}
    public record SkillView(String skillId, String code, String name) {}
    public record SkillsView(List<SkillView> items) {}
    public record ExperienceView(String experienceId, String title, String roleName, String summary,
        String startMonth, String endMonth, boolean ongoing, String portfolioUrl, long rowVersion) {}
    public record ProfileView(String memberId, String profileId, String headline, String bio, String field,
        List<SkillView> skills, boolean matchingOptIn, boolean isPublic, boolean availableForNewWork,
        long rowVersion, List<ExperienceView> experiences) {}
    public record DirectoryEntry(String memberId, String nickname, String headline, String field,
        boolean availableForNewWork, long experienceCount, List<String> skills) {}
    public record DirectoryPage(List<DirectoryEntry> items, String nextCursor) {}
    public record ExperienceSaved(ExperienceView experience, long profileRowVersion) {}
    public record ExperienceDeleted(String experienceId, boolean deleted, long profileRowVersion) {}
}
