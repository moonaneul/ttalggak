package com.ssafy.scope.agreement;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Component;import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;import org.springframework.scheduling.annotation.Scheduled;import org.springframework.transaction.support.TransactionTemplate;
@Component @Profile("db") @ConditionalOnProperty(name="app.matching.worker.enabled",havingValue="true",matchIfMissing=true)
public class DirectInvitationExpiry {
 private final DirectInvitationMapper rows;private final TransactionTemplate transactions;
 public DirectInvitationExpiry(DirectInvitationMapper rows,org.springframework.transaction.PlatformTransactionManager manager){this.rows=rows;this.transactions=new TransactionTemplate(manager);}
 @Scheduled(fixedDelayString="${app.matching.expiry-delay-ms:1000}",initialDelayString="${app.matching.expiry-delay-ms:1000}") public void expire(){try{transactions.executeWithoutResult(s->rows.expire());}catch(RuntimeException ex){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Direct invitation expiry unavailable type={}",ex.getClass().getSimpleName());}}
}
