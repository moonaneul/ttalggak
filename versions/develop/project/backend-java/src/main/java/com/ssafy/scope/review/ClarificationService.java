package com.ssafy.scope.review;
import java.time.ZoneOffset;import java.util.*;
import com.ssafy.scope.notification.NotificationService;
import com.ssafy.scope.common.*;import com.ssafy.scope.matching.MatchingAccess;import com.ssafy.scope.posting.PostingMapper;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import static com.ssafy.scope.review.ReviewDtos.*;
@Service @Profile("db")
public class ClarificationService {
    private final ReviewAccess access;private final ReviewMapper rows;private final PostingMapper postingRows;private final ComparisonService analyses;private final IdempotentCommands commands;
    private final NotificationService notifications;

    public ClarificationService(ReviewAccess access, ReviewMapper rows, PostingMapper postingRows,
                                ComparisonService analyses, IdempotentCommands commands, NotificationService notifications) {
        this.access = access;
        this.rows = rows;
        this.postingRows = postingRows;
        this.analyses = analyses;
        this.commands = commands;
        this.notifications = notifications;
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public Detail ask(long application,Ask input,String key){var b=access.authorize(application,true,true);return commands.run(b.actor().id(),"CLARIFICATION_ASK",key,List.of(application,input),Detail.class,()->{
        access.require(b,input.expectedApplicationVersion(),input.postingRevisionId(),input.applicationRevisionId());long item=MatchingAccess.id(input.itemId());if(postingRows.items(b.posting().revisionId()).stream().noneMatch(i->i.id()==item))throw MatchingAccess.invalid("현재 공고의 기능·조건을 선택해 주세요.");Long run=input.aiRunId()==null?null:MatchingAccess.id(input.aiRunId());if(run!=null)analyses.requireFinding(run,application,item);
        rows.insertThread(b.posting().id(),b.posting().revisionId(),application,b.head().revisionId(),item,b.actor().id(),input.question(),run);
        long thread = rows.lastId();
        notifications.clarificationAsked(b.head().applicantId(), thread, application);
        return detail(b, rows.thread(thread), null, 20);
    });}
    @Transactional(isolation=Isolation.READ_COMMITTED) public Detail reply(long thread,ReplyInput input,String key){var t=required(thread);var b=access.authorize(t.applicationId(),false,true);if(b.actor().id()!=b.head().applicantId())throw new ApiException(403,"ACTION_NOT_ALLOWED","해당 지원서를 제출한 개발자만 답변할 수 있습니다.");return commands.run(b.actor().id(),"CLARIFICATION_REPLY",key,List.of(thread,input),Detail.class,()->{
        access.require(b,input.expectedApplicationVersion(),input.postingRevisionId(),input.applicationRevisionId());var current=rows.lockThread(thread);if(!access.threadCurrent(b,current))throw ReviewAccess.stale();if(current.status().equals("CANCELED"))throw new ApiException(409,"QUESTION_CANCELED","취소된 질문에는 답변할 수 없습니다.");VersionGuard.matches(current.rowVersion(),input.expectedVersion());var latest=rows.latest(thread);int number=latest==null?1:latest.replyNo()+1;
        rows.insertReply(b.head().id(),thread,number,b.actor().id(),input.answer(),input.proposedTerm(),input.additionalAmountWon(),input.additionalDays());
        long reply = rows.lastId();
        if(rows.answered(thread,input.expectedVersion())!=1)throw ReviewAccess.stale();
        touch(b);
        notifications.clarificationReplied(b.posting().ownerId(), b.posting().id(), reply, b.head().id());
        var updated=access.authorize(b.head().id(),false,false);
        return detail(updated,rows.thread(thread),null,20);
    });}
    @Transactional(isolation=Isolation.READ_COMMITTED) public Detail cancel(long thread,Cancel input,String key){var t=required(thread);var b=access.authorize(t.applicationId(),true,false);return commands.run(b.actor().id(),"CLARIFICATION_CANCEL",key,List.of(thread,input),Detail.class,()->{var current=rows.lockThread(thread);VersionGuard.matches(current.rowVersion(),input.expectedVersion());if(rows.cancel(thread,input.expectedVersion())!=1)throw new ApiException(409,"QUESTION_CANCELED","이미 취소된 질문입니다.");if(current.status().equals("ANSWERED")&&current.applicationRevisionId()!=null&&current.applicationRevisionId()==b.head().revisionId()&&current.postingRevisionId()==b.posting().revisionId())touch(b);return detail(access.authorize(b.head().id(),true,false),rows.thread(thread),null,20);});}
    @Transactional(isolation=Isolation.READ_COMMITTED) public Page list(long application,Long cursor,int limit){var b=access.authorize(application,false,false);MatchingAccess.page(cursor,limit);var list=rows.threads(application,cursor,limit+1);var items=list.stream().limit(limit).map(t->view(b,t)).toList();return new Page(items,list.size()>limit?items.getLast().threadId():null);}
    @Transactional(isolation=Isolation.READ_COMMITTED) public Detail get(long thread,Integer cursor,int limit){var t=required(thread);var b=access.authorize(t.applicationId(),false,false);if(limit<1||limit>50||(cursor!=null&&cursor<=0))throw MatchingAccess.invalid("답변 조회 수와 커서를 확인해 주세요.");return detail(b,t,cursor,limit);}
    private Detail detail(ReviewAccess.Basis b,ReviewMapper.ThreadRow t,Integer cursor,int limit){var history=rows.replies(t.id(),cursor,limit+1);var replies=history.stream().limit(limit).map(this::replyView).toList();return new Detail(view(b,t),replies,history.size()>limit?replies.getLast().replyNo():null);}
    private ReviewDtos.Thread view(ReviewAccess.Basis b,ReviewMapper.ThreadRow t){var latest=rows.latest(t.id());return new ReviewDtos.Thread(Long.toString(t.id()),Long.toString(t.applicationId()),Long.toString(t.postingRevisionId()),t.applicationRevisionId()==null?null:Long.toString(t.applicationRevisionId()),Long.toString(t.postingItemId()),Long.toString(t.askedBy()),t.questionText(),t.sourceAiRunId()==null?null:Long.toString(t.sourceAiRunId()),t.status(),t.rowVersion(),b.head().rowVersion(),access.threadCurrent(b,t),rows.replyCount(t.id()),latest==null?null:replyView(latest));}
    private Reply replyView(ReviewMapper.ReplyRow r){return new Reply(Long.toString(r.id()),r.replyNo(),Long.toString(r.answeredBy()),r.answerText(),r.proposedTerm(),r.additionalAmount(),r.additionalDays(),r.createdAt().atOffset(ZoneOffset.UTC));}
    private ReviewMapper.ThreadRow required(long id){var t=rows.thread(id);if(t==null)throw ApiException.hidden();return t;}
    private void touch(ReviewAccess.Basis b){if(rows.touchApplication(b.head().id(),b.head().rowVersion())!=1)throw ReviewAccess.stale();rows.invalidate(b.head().id());rows.invalidateProposals(b.head().id());}
}
