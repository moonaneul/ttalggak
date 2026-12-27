package com.ssafy.scope.reference;

import java.time.LocalDate;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
interface ReferenceProjectMapper {
    // Extensions require an explicit approval and one final, single-key evidence object.
    // Legacy arrays of field names alone never provide an extension value.
    String VALID_EXTENSION = """
        JSON_LENGTH(JSON_EXTRACT(e.approved_fields_json, '$[last]')) = 1
        AND JSON_SCHEMA_VALID(
            '{"type":"array","uniqueItems":true,"items":{"type":"string",
              "enum":["title","sourceName","sourceUrl","locator","agencyName","noticeNumber",
                      "budgetAmountWon","taxTreatment","periodDays","periodStartBasis","periodStartDetail",
                      "actualStartDate","actualEndDate","contractTotalWon"]}}',
            JSON_REMOVE(e.approved_fields_json, '$[last]'))
        """;

    String PROJECTION = """
        SELECT p.id, p.title, s.source_name, d.source_url, e.locator,
            IF(JSON_CONTAINS(e.approved_fields_json, '"agencyName"'), p.agency_name, NULL) AS agency_name,
            IF(JSON_CONTAINS(e.approved_fields_json, '"noticeNumber"'), p.source_notice_no, NULL) AS notice_number,
            IF(JSON_CONTAINS(e.approved_fields_json, '"budgetAmountWon"'), p.budget_amount, NULL) AS budget_amount_won,
            CASE WHEN JSON_CONTAINS(e.approved_fields_json, '"contractTotalWon"')
                AND JSON_TYPE(JSON_EXTRACT(e.approved_fields_json, '$[last].contractTotalWon')) = 'STRING'
                AND (""" + VALID_EXTENSION + """
                )
                THEN JSON_UNQUOTE(JSON_EXTRACT(e.approved_fields_json, '$[last].contractTotalWon'))
            END AS contract_total_won,
            IF(JSON_CONTAINS(e.approved_fields_json, '"taxTreatment"'), p.tax_treatment, NULL) AS tax_treatment,
            IF(JSON_CONTAINS(e.approved_fields_json, '"periodDays"'), p.period_days, NULL) AS period_days,
            IF(JSON_CONTAINS(e.approved_fields_json, '"periodStartBasis"'), p.period_start_basis, NULL) AS period_start_basis,
            CASE WHEN p.period_start_basis = 'UNKNOWN' AND p.period_days > 0
                AND JSON_CONTAINS(e.approved_fields_json, JSON_ARRAY('periodDays', 'periodStartBasis', 'periodStartDetail'))
                AND JSON_TYPE(JSON_EXTRACT(e.approved_fields_json, '$[last].periodStartDetail')) = 'STRING'
                AND (""" + VALID_EXTENSION + """
                )
                THEN JSON_UNQUOTE(JSON_EXTRACT(e.approved_fields_json, '$[last].periodStartDetail'))
            END AS period_start_detail,
            IF(JSON_CONTAINS(e.approved_fields_json, '"actualStartDate"'), p.actual_start_date, NULL) AS actual_start_date,
            IF(JSON_CONTAINS(e.approved_fields_json, '"actualEndDate"'), p.actual_end_date, NULL) AS actual_end_date
        FROM reference_projects p
        JOIN reference_sources s ON s.id = p.source_id AND s.access_type <> 'RESTRICTED'
        JOIN reference_import_batches b ON b.id = p.import_batch_id
            AND b.source_id = p.source_id AND b.status = 'SUCCEEDED'
        JOIN reference_evidence_links e ON e.id = (
            SELECT candidate.id
            FROM reference_evidence_links candidate
            JOIN reference_documents doc ON doc.id = candidate.document_id AND doc.source_id = p.source_id
            WHERE candidate.reference_project_id = p.id
                AND candidate.link_confidence IN ('DIRECT_ID', 'CORROBORATED')
                AND candidate.reviewed_at IS NOT NULL
                AND TRIM(candidate.locator) <> ''
                AND doc.origin_status = 'REAL_OFFICIAL'
                AND doc.rights_status IN ('METADATA_ONLY', 'REUSE_ALLOWED')
                AND doc.rights_reviewed_at IS NOT NULL AND TRIM(doc.rights_evidence) <> ''
                AND JSON_TYPE(candidate.approved_fields_json) = 'ARRAY'
                AND JSON_CONTAINS(candidate.approved_fields_json, JSON_ARRAY('title', 'sourceName', 'sourceUrl', 'locator'))
                AND REGEXP_LIKE(doc.source_url, '^https?://[^@/?#[:space:]]+([/?#]|$)', 'i')
            ORDER BY candidate.reviewed_at DESC, candidate.id DESC
            LIMIT 1
        )
        JOIN reference_documents d ON d.id = e.document_id
        WHERE p.verification_status = 'VERIFIED' AND p.publish_status = 'APPROVED'
        """;

    record Row(long id, String title, String sourceName, String sourceUrl, String locator,
               String agencyName, String noticeNumber, Long budgetAmountWon, String contractTotalWon, String taxTreatment,
               Integer periodDays, String periodStartBasis, String periodStartDetail,
               LocalDate actualStartDate, LocalDate actualEndDate) {}

    @Select(PROJECTION + """
        AND (#{cursor} IS NULL OR p.id < #{cursor})
        AND (#{pattern} IS NULL OR p.title LIKE #{pattern} ESCAPE '!')
        ORDER BY p.id DESC
        LIMIT #{limit}
        """)
    List<Row> search(@Param("pattern") String pattern, @Param("cursor") Long cursor, @Param("limit") int limit);

    @Select(PROJECTION + " AND p.id = #{id}")
    Row find(@Param("id") long id);
}
