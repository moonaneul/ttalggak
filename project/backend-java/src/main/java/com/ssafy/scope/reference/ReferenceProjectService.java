package com.ssafy.scope.reference;

import com.ssafy.scope.common.ApiException;
import java.net.URI;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;
import java.util.regex.Pattern;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.BadSqlGrammarException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("db")
public class ReferenceProjectService {
    public record Item(String referenceProjectId, String recordKind, String title, String agencyName,
                       String noticeNumber, String budgetAmountWon, String contractTotalWon, String taxTreatment, Integer periodDays,
                       String periodStartBasis, String periodStartDetail, LocalDate actualStartDate, LocalDate actualEndDate,
                       String sourceName, String sourceUrl, String locator) {}

    public record Page(List<Item> items, String nextCursor) {}

    private final ReferenceProjectMapper mapper;

    ReferenceProjectService(ReferenceProjectMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public Page search(String query, Long cursor, int limit) {
        if (limit < 1 || limit > 50 || (cursor != null && cursor < 1)
                || (query != null && query.codePointCount(0, query.length()) > 100)) {
            throw new ApiException(400, "VALIDATION_FAILED", "검색어는 100자, 한 페이지는 50건 이내로 입력해 주세요.");
        }
        String pattern = query == null || query.isBlank() ? null
                : "%" + query.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%";
        var visible = new ArrayList<ReferenceProjectMapper.Row>(limit + 1);
        Long before = cursor;
        int batchSize = limit + 1;
        while (visible.size() < batchSize) {
            Long key = before;
            var batch = read(() -> mapper.search(pattern, key, batchSize));
            batch.stream().filter(row -> validPublicUrl(row.sourceUrl()))
                    .limit(batchSize - visible.size()).forEach(visible::add);
            if (batch.size() < batchSize) break;
            before = batch.getLast().id();
        }
        var items = visible.stream().limit(limit).map(ReferenceProjectService::view).toList();
        return new Page(items, visible.size() > limit ? Long.toString(visible.get(limit - 1).id()) : null);
    }

    @Transactional(readOnly = true)
    public Item get(String referenceProjectId) {
        if (!referenceProjectId.matches("REF:[1-9][0-9]{0,18}")) throw ApiException.hidden();
        long id;
        try {
            id = Long.parseLong(referenceProjectId.substring(4));
        } catch (NumberFormatException invalid) {
            throw ApiException.hidden();
        }
        var row = read(() -> mapper.find(id));
        if (row == null || !validPublicUrl(row.sourceUrl())) throw ApiException.hidden();
        return view(row);
    }

    private static Item view(ReferenceProjectMapper.Row row) {
        return new Item("REF:" + row.id(), "HISTORICAL_REFERENCE", row.title(), row.agencyName(), row.noticeNumber(),
                row.budgetAmountWon() == null ? null : row.budgetAmountWon().toString(),
                contractTotal(row.contractTotalWon()), row.taxTreatment(), row.periodDays(), row.periodStartBasis(),
                startDetail(row), row.actualStartDate(),
                row.actualEndDate(), row.sourceName(), row.sourceUrl(), row.locator());
    }

    // Cross-check a reviewed, self-contained duration. Never classify free text without the grant.
    private static final Pattern START_DATE = Pattern.compile(
            "(?<![\\p{L}0-9])착수일부터\\s*([1-9][0-9]*)\\s*일(?:\\s*이내|간)?(?=\\s*(?:$|[,.;·|)\\]’”]))");

    private static String startDetail(ReferenceProjectMapper.Row row) {
        if (!"UNKNOWN".equals(row.periodStartBasis()) || !"START_DATE".equals(row.periodStartDetail())
                || row.periodDays() == null || row.periodDays() <= 0 || row.locator() == null) return null;
        var match = START_DATE.matcher(row.locator());
        if (!match.find() || !row.periodDays().toString().equals(match.group(1))
                || row.locator().indexOf("착수일부터") != row.locator().lastIndexOf("착수일부터")) return null;
        return "START_DATE";
    }

    private static String contractTotal(String value) {
        if (value == null || !value.matches("0|[1-9][0-9]{0,18}")) return null;
        return value.length() == 19 && value.compareTo(Long.toString(Long.MAX_VALUE)) > 0 ? null : value;
    }

    private static boolean validPublicUrl(String value) {
        if (value == null) return false;
        try {
            URI uri = URI.create(value);
            return ("https".equalsIgnoreCase(uri.getScheme()) || "http".equalsIgnoreCase(uri.getScheme()))
                    && uri.getHost() != null && uri.getRawUserInfo() == null;
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static <T> T read(Supplier<T> query) {
        try {
            return query.get();
        } catch (BadSqlGrammarException error) {
            if (error.getSQLException().getErrorCode() == 1146) {
                throw new ApiException(503, "REFERENCE_CATALOG_UNAVAILABLE", "참고 사례 목록을 아직 사용할 수 없어요.");
            }
            throw error;
        }
    }
}
