package com.ssafy.scope.matching;
import com.ssafy.scope.consultation.*;import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;
@Service @Profile("db")
public class AiRunResults {
    private final com.ssafy.scope.agreement.ReviewGuideService guide;private final com.ssafy.scope.agreement.ChangeAnalysisService change;private final MatchingMapper kinds;private final ConsultationTransactions consult;private final RecommendationService recommend;private final com.ssafy.scope.review.ComparisonService compare;
    public AiRunResults(MatchingMapper kinds,ConsultationTransactions consult,RecommendationService recommend,com.ssafy.scope.review.ComparisonService compare,com.ssafy.scope.agreement.ChangeAnalysisService change,com.ssafy.scope.agreement.ReviewGuideService guide){this.guide=guide;this.change=change;this.kinds=kinds;this.consult=consult;this.recommend=recommend;this.compare=compare;}
    public ConsultationDtos.Result get(long id){return switch(String.valueOf(kinds.runKind(id))){case "REVIEW_GUIDE"->guide.get(id);case "CHANGE"->change.get(id);case "COMPARE"->compare.get(id);case "RECOMMEND"->recommend.get(id);default->consult.get(id);};}
    public ConsultationDtos.Revoked revoke(long id,String key){return switch(String.valueOf(kinds.runKind(id))){case "REVIEW_GUIDE"->guide.revoke(id,key);case "CHANGE"->change.revoke(id,key);case "COMPARE"->compare.revoke(id,key);case "RECOMMEND"->recommend.revoke(id,key);default->consult.revoke(id,key);};}
}
