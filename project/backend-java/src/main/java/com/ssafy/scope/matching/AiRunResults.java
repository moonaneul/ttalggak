package com.ssafy.scope.matching;
import com.ssafy.scope.consultation.*;import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;
@Service @Profile("db")
public class AiRunResults {
    private final MatchingMapper kinds;private final ConsultationTransactions consult;private final RecommendationService recommend;
    public AiRunResults(MatchingMapper kinds,ConsultationTransactions consult,RecommendationService recommend){this.kinds=kinds;this.consult=consult;this.recommend=recommend;}
    public ConsultationDtos.Result get(long id){return "RECOMMEND".equals(kinds.runKind(id))?recommend.get(id):consult.get(id);}
    public ConsultationDtos.Revoked revoke(long id,String key){return "RECOMMEND".equals(kinds.runKind(id))?recommend.revoke(id,key):consult.revoke(id,key);}
}
