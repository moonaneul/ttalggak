package com.ssafy.scope.matching;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.stereotype.Component;import org.springframework.transaction.annotation.Transactional;import org.springframework.scheduling.annotation.Scheduled;import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
@Service @Profile("db")
class InvitationExpiryTransactions {private final MatchingMapper rows;InvitationExpiryTransactions(MatchingMapper rows){this.rows=rows;}@Transactional public void expire(long posting){if(rows.lockPosting(posting)!=null)rows.expirePosting(posting);}}
@Component @Profile("db") @ConditionalOnProperty(name="app.matching.worker.enabled",havingValue="true",matchIfMissing=true)
public class InvitationExpiry {
    private final InvitationExpiryTransactions transactions;private final MatchingMapper rows;public InvitationExpiry(InvitationExpiryTransactions transactions,MatchingMapper rows){this.transactions=transactions;this.rows=rows;}
    @Scheduled(fixedDelayString="${app.matching.expiry-delay-ms:1000}",initialDelayString="${app.matching.expiry-delay-ms:1000}") public void expire(){try{for(long posting:rows.duePostings())transactions.expire(posting);}catch(RuntimeException ex){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Invitation expiry unavailable type={}",ex.getClass().getSimpleName());}}
}
