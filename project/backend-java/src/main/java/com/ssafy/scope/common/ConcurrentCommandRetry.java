package com.ssafy.scope.common;

import java.util.function.Supplier;
import org.springframework.dao.PessimisticLockingFailureException;
import org.springframework.stereotype.Component;

/** Call outside a transactional service proxy, so each retry starts after full rollback. */
@Component
public class ConcurrentCommandRetry {
    public <T> T run(Supplier<T> command){
        for(int attempt=0;;attempt++){
            try{return command.get();}
            catch(PessimisticLockingFailureException e){
                if(attempt>=2)throw new ApiException(409,"CONCURRENT_CHANGE","동시에 변경된 내용이 있습니다. 최신 상태를 확인하고 다시 시도해 주세요.");
                // No policy timeout: a short contention backoff between independent transactions.
                java.util.concurrent.locks.LockSupport.parkNanos((attempt+1)*10_000_000L);
                if(Thread.currentThread().isInterrupted())throw new ApiException(409,"CONCURRENT_CHANGE","요청이 중단되었습니다. 현재 상태를 확인해 주세요.");
            }
        }
    }
}
