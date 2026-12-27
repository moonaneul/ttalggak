package com.ssafy.scope.agreement;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;import java.util.List;import com.ssafy.scope.matching.MatchingAccess;
@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class ProposalFlowRouter {
 private final AgreementService initial;private final ChangeService changes;private final ChangeMapper rows;private final ChangeAccess access;
 public ProposalFlowRouter(AgreementService initial,ChangeService changes,ChangeMapper rows,ChangeAccess access){this.initial=initial;this.changes=changes;this.rows=rows;this.access=access;}
 public AgreementDtos.View get(long id){return changes.handles(id)?changes.getProposal(id):initial.get(id);}
 public AgreementDtos.View submit(long id,AgreementDtos.Submit in,String key){return changes.handles(id)?changes.submit(id,in,key):initial.submit(id,in,key);}
 public AgreementDtos.View decide(long id,AgreementDtos.Decision in,String action,String key){return changes.handles(id)?changes.decide(id,in,action,key):initial.decide(id,in,action,key);}
 public AgreementDtos.Page list(long workspace,Long cursor,int limit){var locked=access.lock(workspace,null,false);MatchingAccess.page(cursor,limit);var ids=rows.proposals(workspace,locked.basis().actor().id(),cursor,limit+1);List<AgreementDtos.View> items=ids.stream().limit(limit).map(this::get).toList();return new AgreementDtos.Page(items,ids.size()>limit?items.getLast().proposalId():null);}
}
