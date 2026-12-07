package com.ssafy.scope.contractv3;
public final class AiDtos {
 private AiDtos() {}
 public record Agreement(String revision_id, String snapshot_hash, java.util.List<Item> items, Long total_amount_won, java.util.List<Criterion> criteria) {}
 public record Answer(String item_id, String state, String text) {}
 public record Candidate(String member_id, Long profile_revision, java.util.List<String> skills, java.util.List<Experience> experiences) {}
 public record ChangePayload(Agreement agreement, String request_text) {}
 public record ChangeRequest(String schema_version, String request_id, Context context, java.util.List<Source> sources, Restrictions restrictions, String task, ChangePayload payload) {}
 public record ComparePayload(Scope posting, String application_revision_id, java.util.List<Answer> answers) {}
 public record CompareRequest(String schema_version, String request_id, Context context, java.util.List<Source> sources, Restrictions restrictions, String task, ComparePayload payload) {}
 public record ConsultPayload(String brief, java.util.List<Item> known_items, java.util.List<QuestionAnswer> answers) {}
 public record ConsultRequest(String schema_version, String request_id, Context context, java.util.List<Source> sources, Restrictions restrictions, String task, ConsultPayload payload) {}
 public record Context(String draft_id, Long draft_version, String posting_revision_id, String application_revision_id, String workspace_id, String agreement_revision_id, String work_request_id, String delivery_id, Long state_epoch, Long evidence_epoch, String scope_hash) {}
 public record Correction(String criterion_id, String observed_problem, String corrected_work, java.util.List<String> evidence_source_ids) {}
 public record Criterion(String criterion_id, String requirement_id, String expected_result, java.util.List<String> source_ids) {}
 public record Delivery(String delivery_id, String previous_delivery_id, Long evidence_epoch, java.util.List<Correction> corrections) {}
 public record Experience(String experience_id, String title, java.util.List<String> implemented_features, String source_id) {}
 public record Item(String item_id, String item_key, String kind, String title, String text, String state, java.util.List<String> source_ids) {}
 public record QuestionAnswer(String question_id, String answer_text) {}
 public record RecommendPayload(Scope posting, java.util.List<Candidate> candidates) {}
 public record RecommendRequest(String schema_version, String request_id, Context context, java.util.List<Source> sources, Restrictions restrictions, String task, RecommendPayload payload) {}
 public record Restrictions(Boolean read_only, Boolean allowlisted_sources_only, Boolean external_fetch_allowed) {}
 public record ReviewPayload(Agreement agreement, Delivery delivery) {}
 public record ReviewRequest(String schema_version, String request_id, Context context, java.util.List<Source> sources, Restrictions restrictions, String task, ReviewPayload payload) {}
 public record Scope(String revision_id, String snapshot_hash, java.util.List<Item> items) {}
 public record Source(String source_id, String kind, String role, Long version, String content_hash, String text, String document_id, Long start_offset, Long end_offset) {}
 public record ChangeOK(String schema_version, String request_id, Context context_echo, java.util.List<String> used_source_ids, java.util.List<String> warnings, String task, String status, ChangeResult result, Object error) {}
 public record ChangeResult(String classification_candidate, java.util.List<String> related_requirement_ids, String explanation, java.util.List<String> questions, Object price_delta, java.util.List<String> source_ids) {}
 public record CompareOK(String schema_version, String request_id, Context context_echo, java.util.List<String> used_source_ids, java.util.List<String> warnings, String task, String status, CompareResult result, Object error) {}
 public record CompareResult(java.util.List<Finding> findings) {}
 public record ConsultOK(String schema_version, String request_id, Context context_echo, java.util.List<String> used_source_ids, java.util.List<String> warnings, String task, String status, ConsultResult result, Object error) {}
 public record ConsultResult(java.util.List<Item> suggested_items, java.util.List<String> excluded_item_keys, java.util.List<Question> questions, java.util.List<String> unresolved_topics) {}
 public record Error(String code, String message, Boolean retryable) {}
 public record Failure(String schema_version, String request_id, Context context_echo, java.util.List<String> used_source_ids, java.util.List<String> warnings, String task, String status, Object result, Error error) {}
 public record Finding(String item_id, String status, String explanation, String question, java.util.List<String> source_ids) {}
 public record Guide(String criterion_id, String requirement_id, java.util.List<String> steps, String expected_result, java.util.List<String> source_ids) {}
 public record Match(String member_id, java.util.List<String> matched_item_ids, java.util.List<String> unverified_item_ids, java.util.List<String> reasons, java.util.List<String> source_ids) {}
 public record Question(String question_id, java.util.List<String> related_item_ids, String question, String reason) {}
 public record RecommendOK(String schema_version, String request_id, Context context_echo, java.util.List<String> used_source_ids, java.util.List<String> warnings, String task, String status, RecommendResult result, Object error) {}
 public record RecommendResult(String outcome, java.util.List<Match> candidates) {}
 public record ReviewOK(String schema_version, String request_id, Context context_echo, java.util.List<String> used_source_ids, java.util.List<String> warnings, String task, String status, ReviewResult result, Object error) {}
 public record ReviewResult(java.util.List<Guide> guide_items, java.util.List<String> missing_environment, String execution_status, String overall_acceptance) {}
}
